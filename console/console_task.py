"""任務監控：登記「本人交代的、不能在同一則回覆裡給出結果」的事，頁面最上面一列據此顯示進行中的任務。

    console_task.py <專案> open "標題" [--msg 訊息id] [--owner 名字] [--eta 文字] [--note 文字] [--state doing|waiting_zhi|blocked]   -> 印出新 id
    console_task.py <專案> update <id> [--title 新標題] [--note 文字] [--eta 文字] [--state doing|waiting_zhi|blocked] [--owner 名字]
    console_task.py <專案> done <id> [--note 結果一句話] [--kind 改程式|改規格|兩者都改|不用改]
    console_task.py <專案> open|update ... --due 期限                                       （12-08）期限：YYYY-MM-DD HH:MM、MM-DD、HH:MM、今天 18:00；「無」清掉
    console_task.py <專案> guess-due [--dry-run]                                          （12-08）舊資料從「預計」猜一次期限（標 due_guess＝猜的）
    console_task.py <專案> list                                                                  -> 未結案的，含已過多久

開發者待辦（12-05 本人 00:52 同意；任務的前段，同一個 tasks.json、同一個 id）：
    console_task.py 總監 note "內容" [--for 專案]       記一筆：狀態「未交辦」（todo），不催、不進任務監控；預設不選專案
    console_task.py 總監 assign <id> --to 專案 [--owner 哪一格]   交辦：同一筆（同 id）搬到那個專案的 tasks.json，變成一般的進行中任務，
                                                                 並在那個專案的對話留一則交辦（主企劃的監看會收到）
    結案照舊用 done；開發者待辦的那筆結案時，在該專案對話寫一行「〔開發者待辦〕已完成」（紀錄頁查得到），待辦清單不再列。
  給各格：本人在對話裡說「幫我記著…」時，跑 python console_task.py 總監 note "那件事" 記進開發者待辦（知道是哪個專案就加 --for 專案）。

資料：<專案>\\控制台\\data\\tasks.json，一個陣列，每筆
  {"id","title","msg","owner","state","eta","note","opened_at","updated_at","closed_at"}
  state：todo 未交辦（開發者待辦，還沒交出去）、doing 進行中、waiting_zhi 等本人決定、blocked 卡住、done 已結案。
  開發者待辦那幾筆另有 dev_todo: true、for_project（可空）、by（誰記的）、assigned_at、moved_from。
  --owner 本人的工作一律記成 waiting_zhi（等本人決定），不算這格久沒更新（工作單 16）。
每次 update 都會更新 updated_at（等於報平安）。提醒與標紅（12-08 總監，配合做事風格第 10 條「中間不逐輪回報」）：
  有期限（--due）的只看期限，過了期限才提醒一次、頁面標紅；沒期限的才看沒更新的時間，滿 2 小時提醒一次、滿 3 小時頁面標紅。
已結案的留在檔案裡（頁面只顯示最近 24 小時），沒有刪除功能。

交辦清單（12-07 本人 03:33 同意示意；以下都是加的，上面的用法照舊）：
    open 另外可加  --pane 格號（例 w1:p1；誰在做，對到 AI 視窗）  --said-by 名字（不是本人直接交代時寫誰派的，例 總監）
                   --state scheduled 排定：要配 --start 時間（HH:MM 或 YYYY-MM-DD HH:MM）或 --after 前一件的 id；
                   開始前不提醒、不標紅，到了時間（或前一件結案）自動變進行中。
                   --after 的 id 在 tasks.json 和歸檔（全部月份）都找不到就報錯；前一件已歸檔的照歸檔判斷有沒有結案。
    --msg 帶本人那則話的對話編號（頁面「看原話」靠它跳回對話；12-07 總監：新開的工作一律帶）。
          找得到那則話就記下 said（時間、前 200 字）。
    update 另外可加 --pane、--start、--after、--result（見下）；每次 --note 都會多留一行進度（notes，最多 50 行），舊的不再被蓋掉。
    done（也可以寫 close）另外可加 --result 種類:值[ | 說明]，可重複。種類：提交、合併、檔案、網址、截圖。
          例：--result 提交:856eaac --result "截圖:<截圖路徑>\\a.png | 實作截圖"
          頁面上「標完成」至少要有一項結果；指令列照舊可以不帶（舊用法不壞），頁面會標「沒填結果」。
    verify <id> --note 驗了什麼 --evidence 證據路徑 [--by 名字]
                             回報已驗：畫面是灰色空心勾＋「某某回報已驗，未經本人確認」，不是綠勾、不算驗收；--by 標「自稱」。
                             綠勾＝已結案＋有結果＋本人在網頁登入（Cloudflare 簽章驗過）後按確認。結案後補結果：update <id> --result 種類:值
                             （綠勾之後內容鎖住：再補結果會退回未確認、留紀錄，要本人重新確認；也不再收回報）
    --said-by 不能填本人：本人說的只能用 --msg 對到那一則（伺服器記了簽章驗過的才算）。done 記的 done_by 是自稱（格號來自環境變數）。
    console_task.py mine [--pane 格號]   列出所有專案裡交給這一格（預設：這一格自己的 HERDR_PANE_ID）還沒結案的工作。
    migrate [--alias 對照.json] [--dry-run]   舊資料補欄位：標題裡「（你 MM-DD HH:MM）」補 said.at（對得到唯一一則本人訊息才補 chat_id）、
          owner 照對照表補 pane；對不上的不猜、不動。
你交辦的事（2027-01-02）：本人講的話自動列成一筆「還沒人接」（state＝unclaimed，console_asks.py 每分鐘掃）。接手三種寫法：
    update <id> --owner 誰 --pane 格號 --note "怎麼做"     直接接那一筆（沒寫誰做就記主企劃）
    open "標題" --msg 編號 …                              那則話還沒人接就接那一筆，不會多一筆；已經有人接了才另開一件
    skip <id> --why "原因"                                這句不用做（本人在頁面看得到，可以改回要做）
    split <id> --part "標題 | 誰做 | 格號 | 原話片段" --part …   一則話拆成幾件（後三格可以不寫；原話片段要照抄）
    hold <id> --quote "本人說先等等的那句話"                停著，不催不標紅；update <id> --state doing 恢復
    steps <id> --step "做第一段" --step "本人:看並排" --step …    設步驟，「本人:」開頭的要本人打勾；不帶 --step 就印出現在的步驟
    step <id> --note "進度"                               現在這一步做完、往下一步；停在等本人打勾時會被擋（打勾只有本人在中控台按才算）
                                                         送打勾卡：console_show.py … --options "可以" "退回，再改" --task <id> --tick-option "可以"
    review-list [專案]／<專案> review <訊息編號> --none 或 --add "漏掉的原話片段"      便利貼判讀格複查漏件
歸檔：結案時整筆寫一行進 data\\tasks_archive\\YYYY-MM.jsonl（只追加、永久留著）；寫成功才記 archived_at。
      結案超過 24 小時、而且已經歸檔的，才從 tasks.json 拿掉（歸檔寫不進去就留在 tasks.json，下次再試）。
      同一筆之後又有變動（例如驗收確認）就再追加一行，讀的時候同一個 id 以最後一行為準。
"""
import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import console_lib as L
from console_config import owner_name as _owner  # 12-04 C4：本人的稱呼讀設定
import console_config as _cfg  # noqa: E402  12-10 OSS：工作頁模式判斷

STATES = ("doing", "waiting_zhi", "blocked", "done", "replied", "todo", "scheduled", "unclaimed", "hold")  # unclaimed：本人講的、還沒人接（console_asks.py 列入）  # todo：開發者待辦還沒交出去（不催、不進任務監控）  # replied：本人已回覆，等這格接手（伺服器回答當下設；console_nudge 每分鐘補救，12-08）
OPEN_STATES = ("doing", "waiting_zhi", "blocked", "scheduled")  # 指令列 open／update 可以設的（scheduled＝排定，12-07 交辦清單）
KINDS = ("改程式", "改規格", "兩者都改", "不用改")  # 12-04 P7：試玩回饋交辦的工作，主企劃標明怎麼處理
STATE_ZH = {"todo": "未交辦", "doing": "進行中", "waiting_zhi": "等你", "blocked": "卡住", "done": "已完成", "replied": _owner() + " 已回覆，等這格接手",
            "scheduled": "排定", "unclaimed": "還沒人接", "hold": "停著"}
RESULT_KINDS = ("提交", "合併", "檔案", "網址", "截圖")
NOTES_MAX = 50
ARCHIVE_DIR = "tasks_archive"
KEEP_HOURS = 24
PANE_RE = re.compile(r"^[\w:.\-]{1,40}$")


def said_re():
    """標題裡「（你 MM-DD HH:MM）」這種寫法（稱呼也收設定裡本人的名字）。"""
    names = ["你", "本人"] + ([re.escape(_owner())] if _owner() else [])
    return re.compile(r"[（(]\s*(?:%s)\s*(\d{1,2})-(\d{1,2})\s+(\d{1,2}):(\d{2})" % "|".join(names))


def ago(ts):
    try:
        sec = (datetime.now().astimezone() - datetime.fromisoformat(ts)).total_seconds()
    except (TypeError, ValueError):
        return "?"
    m = int(max(0, sec) // 60)
    if m < 1:
        return "剛剛"
    if m < 60:
        return "%d 分鐘前" % m
    h, r = divmod(m, 60)
    if h < 24:
        return "%d 小時%s前" % (h, " %d 分" % r if r else "")
    return "%d 天前" % (h // 24)


def load(path):
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    return d if isinstance(d, list) else []


def find(tasks, tid):
    hit = next((t for t in tasks if isinstance(t, dict) and t.get("id") == tid), None)
    if hit is None:
        sys.exit("找不到任務 %s（用 list 看目前的 id）" % tid)
    return hit


def is_owner(owner):
    """負責人是不是本人本人（比對 owner.name，不分大小寫）。"""
    return str(owner or "").strip().lower() == _owner().strip().lower()


class TaskError(Exception):
    pass


def _path(project):
    return os.path.join(L.data_dir(project), "tasks.json")


def note_add(project, title, for_project="", by="", by_pane=""):
    """開發者待辦：記一筆（未交辦）。回那一筆。by_pane：從格子的指令列記的，記下那一格（格子自己記的不提醒總監）。"""
    title = " ".join(str(title or "").split())
    if not title:
        raise TaskError("內容是空的")
    if len(title) > 300:
        raise TaskError("一筆最多 300 字")
    data = L.data_dir(project)
    with L.DataLock(data):
        tasks = load(os.path.join(data, "tasks.json"))
        now = L.now_ts()
        t = {"id": L.new_id("t"), "title": title, "msg": "", "owner": "", "state": "todo", "eta": "", "note": "",
             "opened_at": now, "updated_at": now, "closed_at": None, "dev_todo": True,
             "for_project": str(for_project or "").replace("\\", "/").strip("/"), "by": str(by or "")[:40]}
        if by_pane:
            t["by_pane"] = str(by_pane)[:40]
        tasks.append(t)
        L.write_json(os.path.join(data, "tasks.json"), tasks)
    return t


def assign(project, tid, to_project, owner="", by="", sig=None):
    """開發者待辦：把一筆未交辦的交給專案（或那個專案的某一格）。同一個 id，搬到目標專案的 tasks.json，狀態變進行中。"""
    if by not in ("", "local", "本機") and sig != "ok":   # 12-07 總監：沒帶驗過的請求結果就不准標本人（這一行會送進主企劃格）；先擋，什麼都不改
        raise TaskError("這次的 Cloudflare 登入憑證沒驗過，不能用本人的名字交辦")
    to_project = str(to_project or "").replace("\\", "/").strip("/")
    if not to_project:
        raise TaskError("要選交給哪個專案")
    src, dst = L.data_dir(project), L.data_dir(to_project)
    owner = " ".join(str(owner or "").split())[:40] or L.lead_name(to_project)
    same = os.path.normcase(os.path.realpath(src)) == os.path.normcase(os.path.realpath(dst))
    first, second = sorted({src, dst}, key=lambda x: os.path.normcase(os.path.realpath(x)))[:2] if not same else (src, src)
    with L.DataLock(first):
        with (L.DataLock(second) if not same else _Null()):
            tasks = load(os.path.join(src, "tasks.json"))
            t = next((x for x in tasks if isinstance(x, dict) and x.get("id") == tid), None)
            if t is None or not t.get("dev_todo"):
                raise TaskError("開發者待辦裡找不到這一筆：%s" % tid)
            if t.get("state") != "todo":
                raise TaskError("這一筆已經交辦過了（%s）" % STATE_ZH.get(t.get("state"), t.get("state")))
            now = L.now_ts()
            t.update({"owner": owner, "state": "waiting_zhi" if is_owner(owner) else "doing", "updated_at": now, "assigned_at": now,
                      "for_project": to_project, "note": "剛交辦"})
            if not same:
                tasks = [x for x in tasks if x is not t]
                t["moved_from"] = project.replace("\\", "/").strip("/")
                dtasks = load(os.path.join(dst, "tasks.json"))
                if any(isinstance(x, dict) and x.get("id") == tid for x in dtasks):
                    raise TaskError("目標專案已經有同一個編號的任務")
                dtasks.append(t)
                L.write_json(os.path.join(dst, "tasks.json"), dtasks)
            L.write_json(os.path.join(src, "tasks.json"), tasks)
            who = "" if owner in ("主企劃", L.lead_name(to_project)) or L.window_for(dst, task=t) != dst else "（負責：%s；請轉給它）" % owner
            # 12-05 總監：身分照實標。指令列（各格、測試）呼叫沒帶 by＝本機，不冒用本人的名字
            who_by = by or "local"
            L.append_window(dst, task=t, rec={"id": L.new_id("m"), "at": now, "from": "boss", "who": who_by, "by": "", "kind": "chat", "auto": True,
                "text": "〔開發者待辦〕%s 交辦：%s%s\n已開工作 %s（專案頁最上面的任務）。進度用 python console_task.py %s update %s --note \"進度\"；做完用 done。"
                        % ("本機指令" if who_by == "local" else who_by, t["title"], who, tid, to_project, tid),
                "data": {"task": tid, "op": "dev_todo_assign", "owner": owner}, **({"auth": "local"} if who_by in ("local", "本機") else {"auth": "cf", "cf_sig": "ok"})})
    return t


class _Null:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def record_done(project, t):
    """開發者待辦那一筆結案：在該專案對話寫一行（紀錄頁查得到）。"""
    L.append_window(L.data_dir(project), task=t, rec={"id": L.new_id("s"), "at": L.now_ts(), "from": "system", "who": "系統", "kind": "dev_todo_done",
        "text": "〔開發者待辦〕已完成：%s%s（工作 %s，%s）。這一行是系統自動寫的。" % (
            t.get("title") or "", "；" + t["note"] if t.get("note") and t.get("note") != "剛交辦" else "", t.get("id"),
            # 12-05 總監：沒交辦過的不寫「主企劃 交辦」；交辦過的寫實際交給誰
            "交給 %s" % t["owner"] if t.get("assigned_at") and t.get("owner") else "自己記的，沒有交辦"),
        "data": {"task": t.get("id"), "op": "dev_todo_done"}})


# ---------------- 交辦清單（12-07）：原話、格子、進度歷史、結果、驗收、排定、歸檔 ----------------

def _ts(s):
    try:
        d = datetime.fromisoformat(str(s))
        return d if d.tzinfo else d.astimezone()
    except (TypeError, ValueError):
        return None


def add_note(t, text, at):
    """進度多留一行（最新在前，最多 NOTES_MAX 行）；note 照舊放最新那一句（舊的頁面與程式讀它）。"""
    text = " ".join(str(text or "").split())[:500]
    if not text:
        return
    t["note"] = text
    notes = t.get("notes") if isinstance(t.get("notes"), list) else []
    t["notes"] = ([{"at": at, "text": text}] + notes)[:NOTES_MAX]


def parse_result(s):
    """「種類:值[ | 說明]」→ {"kind","value","label"}；格式不對丟 TaskError。"""
    s = str(s or "").strip()
    kind, sep, rest = s.partition(":")
    if not sep and "：" in s:
        kind, sep, rest = s.partition("：")
    kind = kind.strip()
    if kind not in RESULT_KINDS:
        raise TaskError("結果的種類要是 %s 其中一個，寫成 種類:值（例 提交:856eaac）" % "、".join(RESULT_KINDS))
    value, _, label = rest.partition(" | ")
    value, label = value.strip(), label.strip()
    if not value or len(value) > 400 or len(label) > 80:
        raise TaskError("結果的值是空的或太長（值最多 400 字、說明最多 80 字）")
    return {"kind": kind, "value": value, "label": label}


def add_results(t, results):
    cur = t.get("results") if isinstance(t.get("results"), list) else []
    for r in results:
        if not any(isinstance(x, dict) and x.get("kind") == r["kind"] and x.get("value") == r["value"] for x in cur):
            cur.append(r)
    if len(cur) > 30:
        raise TaskError("結果最多 30 項")
    t["results"] = cur


def parse_start(s, now=None):
    """--start：HH:MM（今天；已經過了就是明天）或 YYYY-MM-DD HH:MM 或 ISO。回 ISO 字串；看不懂丟 TaskError。"""
    s = str(s or "").strip()
    now = now or datetime.now().astimezone()
    m = re.match(r"^(\d{1,2}):(\d{2})$", s)
    try:
        if m:
            d = now.replace(hour=int(m.group(1)), minute=int(m.group(2)), second=0, microsecond=0)
            if d < now - timedelta(minutes=1):
                d += timedelta(days=1)
        else:
            d = datetime.fromisoformat(s.replace(" ", "T"))
            d = d if d.tzinfo else d.astimezone()
    except ValueError:
        raise TaskError("開始時間看不懂：%s（寫 HH:MM 或 YYYY-MM-DD HH:MM）" % s)
    return d.isoformat(timespec="seconds")


REL_DAYS = {"今天": 0, "今日": 0, "今晚": 0, "明天": 1, "明日": 1, "後天": 2}


def _at(day, hh=None, mm=None):
    """那一天的 HH:MM（沒給時間＝當天 23:59）→ ISO（帶本機時區）。"""
    if hh is None:
        hh, mm = 23, 59
    return day.replace(hour=int(hh), minute=int(mm), second=0, microsecond=0).isoformat(timespec="seconds")


def parse_due(s, now=None):
    """--due 期限（12-08 本人通過交辦徽章示意）：YYYY-MM-DD [HH:MM]、MM-DD [HH:MM]、HH:MM（今天）、今天／明天／後天 [HH:MM]。
    只有日期＝那天 23:59。空字串或「無」＝清掉期限（回 ""）。看不懂丟 TaskError。"""
    s = " ".join(str(s or "").split())
    if s in ("", "無", "none", "-"):
        return ""
    now = now or datetime.now().astimezone()
    m = re.match(r"^(今天|今日|今晚|明天|明日|後天)(?:\s*(\d{1,2}):(\d{2}))?$", s)
    if m:
        return _at(now + timedelta(days=REL_DAYS[m.group(1)]), m.group(2), m.group(3))
    m = re.match(r"^(\d{1,2}):(\d{2})$", s)
    if m:
        return _at(now, m.group(1), m.group(2))
    m = re.match(r"^(?:(\d{4})-)?(\d{1,2})-(\d{1,2})(?:[ T](\d{1,2}):(\d{2}))?$", s)
    if m:
        try:
            d = now.replace(year=int(m.group(1) or now.year), month=int(m.group(2)), day=int(m.group(3)))
            return _at(d, m.group(4), m.group(5))
        except ValueError:
            pass
    try:
        d = datetime.fromisoformat(s)
        return (d if d.tzinfo else d.astimezone()).isoformat(timespec="seconds")
    except ValueError:
        raise TaskError("期限看不懂：%s（寫 YYYY-MM-DD HH:MM、MM-DD、HH:MM、今天 18:00 或 明天；寫「無」清掉）" % s)


def guess_due(eta, anchor_iso):
    """從自由文字的「預計」猜期限（舊資料用，猜一次；示意 12-08）。anchor＝這件最後更新的時間（「今天」「18:00」以那天算）。
    規則：寫了日期（MM-DD 或 YYYY-MM-DD）就是那天；寫了今天／明天／後天或只寫時間，就是 anchor 那天（加天數）；
    時間取文字裡最後一個 HH:MM，沒有就當天 23:59。都沒有（「兩個工作天內」「你回家後」）＝猜不出，回 ""。"""
    s = str(eta or "")
    try:
        a = datetime.fromisoformat(str(anchor_iso))
        a = a if a.tzinfo else a.astimezone()
    except (TypeError, ValueError):
        return ""
    times = re.findall(r"(?<!\d)(\d{1,2}):(\d{2})(?!\d)", s)
    hh, mm = (times[-1] if times else (None, None))
    if hh is not None and not (0 <= int(hh) <= 23 and 0 <= int(mm) <= 59):
        hh = mm = None
    m = re.search(r"(?<!\d)(?:(\d{4})-)?(\d{1,2})-(\d{1,2})(?!\d)", s)
    if m:
        try:
            d = a.replace(year=int(m.group(1) or a.year), month=int(m.group(2)), day=int(m.group(3)))
            if not m.group(1) and d < a - timedelta(days=180):   # 12 月寫 01-05 是明年
                d = d.replace(year=d.year + 1)
            return _at(d, hh, mm)
        except ValueError:
            pass
    rel = [REL_DAYS[w] for w in REL_DAYS if w in s]
    if rel or hh is not None:
        return _at(a + timedelta(days=max(rel) if rel else 0), hh, mm)
    return ""


def set_due(t, due, guessed=False):
    if due:
        t["due"] = due
        if guessed:
            t["due_guess"] = True
        else:
            t.pop("due_guess", None)
    else:
        t.pop("due", None)
        t.pop("due_guess", None)
    t.pop("due_nudged", None)


def mark_waiting(t, now_iso):
    """等本人的開始時間（「有空再說」滿 7 天浮上來一次用）：進等你時記，離開等你時清掉。"""
    if t.get("state") == "waiting_zhi":
        if not t.get("waiting_since"):
            t["waiting_since"] = now_iso
            t.pop("resurfaced_at", None)
    else:
        t.pop("waiting_since", None)
        t.pop("resurfaced_at", None)


def guess_all(tasks, now_iso=None):
    """舊資料補一次：沒有期限的（沒結案）從「預計」猜、標 due_guess；等你的沒有 waiting_since 就用開單時間。回 (猜到幾筆, 補等你幾筆)。"""
    n = w = 0
    for t in tasks:
        if not isinstance(t, dict) or t.get("state") in ("done", "todo"):
            continue
        if "due" not in t and t.get("eta"):
            g = guess_due(t.get("eta"), t.get("updated_at") or t.get("opened_at"))
            if g:
                set_due(t, g, guessed=True)
                n += 1
        if t.get("state") == "waiting_zhi" and not t.get("waiting_since"):
            t["waiting_since"] = t.get("opened_at") or now_iso or L.now_ts()
            w += 1
    return n, w


def find_chat(data, mid):
    """對話裡 id＝mid 的那一則；找不到回 None。"""
    p = os.path.join(data, "chat.jsonl")
    if not mid or not os.path.isfile(p):
        return None
    with open(p, encoding="utf-8", errors="replace") as f:
        for ln in f:
            if mid not in ln:
                continue
            try:
                r = json.loads(ln)
            except ValueError:
                continue
            if isinstance(r, dict) and r.get("id") == mid:
                return r
    return None


SIG_FIELD = "cf_sig"   # 對話那一行：伺服器用 cf_access.verify 驗過 Cloudflare 簽章時記 "ok"（auth＝cf 只代表登入欄位是本人信箱，observe 模式下沒驗簽章）


def is_owner_line(r):
    """本人親口說的那一則（不是系統代寫、不是模組按鈕組出來的）。"""
    d = r.get("data") if isinstance(r.get("data"), dict) else {}
    # 重測退回四（總監 12-07）：一定要本人經外部登入打的才算；本機直連、沒有 auth 的舊行一律不算。
    # 52842c0 重測退回（總監 12-07）：auth＝cf 只看登入欄位，本機程式帶本人信箱標頭也拿得到；要伺服器另記簽章驗過（cf_sig＝ok）才算
    return (r.get("from") == "boss" and r.get("auth") == "cf" and r.get(SIG_FIELD) == "ok"
            and not r.get("auto") and not d.get("op") and not d.get("task"))


def owner_word(s):
    """這個名字是不是在指本人（本人的稱呼、「你」、「本人」）：指令列不能用它自己標成本人說的。"""
    s = str(s or "").strip()
    return bool(s) and (s in ("你", "本人") or is_owner(s))


def said_of(data, mid, said_by=""):
    """--msg 那則話 → said；找不到回 None。said.by：簽章驗過的本人那一則才是本人；其他照 --said-by 或那一行的 who，
    但一律不會是本人（「你說的」只能來自對得到、簽章驗過的那一則，總監 12-07）。"""
    r = find_chat(data, mid)
    if not r:
        return None
    if is_owner_line(r):
        by = _owner()
    elif r.get("from") == "boss":   # 本人那一側但沒驗過簽章（本機直連、舊行沒有 auth、observe 下只有登入欄位）：不借用名字
        by = said_by or ("本機" if r.get("auth") == "local" else "")
    else:
        by = said_by or str(r.get("who") or r.get("from") or "")
    if owner_word(by) and not is_owner_line(r):
        by = ""
    return {"at": r.get("at") or "", "chat_id": mid, "quote": " ".join(str(r.get("text") or "").split())[:200], "by": by[:40]}


def archive_file(data, t):
    month = str(t.get("closed_at") or L.now_ts())[:7]
    if not re.match(r"^\d{4}-\d{2}$", month):
        month = L.now_ts()[:7]
    return os.path.join(data, ARCHIVE_DIR, month + ".jsonl")


def archive_append(data, t):
    """整筆寫一行進當月歸檔（只追加）。成功回 True；寫不進去回 False（呼叫端就不要從 tasks.json 拿掉）。"""
    try:
        p = archive_file(data, t)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        rec = dict(t)
        rec["archived_at"] = L.now_ts()
        line = (json.dumps(rec, ensure_ascii=False) + "\n").encode("utf-8")
        with open(p, "ab+") as f:
            # 重測退回三：上一次寫到一半斷掉、檔尾沒有換行時，先補一個換行，這一筆才不會接在半行後面一起讀不出來
            f.seek(0, os.SEEK_END)
            if f.tell() > 0:
                f.seek(-1, os.SEEK_END)
                if f.read(1) != b"\n":
                    line = b"\n" + line
            f.seek(0, os.SEEK_END)
            f.write(line)
            f.flush()
            os.fsync(f.fileno())
        t["archived_at"] = rec["archived_at"]
        return True
    except OSError:
        return False


def archive_read(data, months=None):
    """歸檔裡的工作（同一個 id 以最後一行為準）。months：只讀這幾個月（["2026-12"]）；None＝全部。"""
    d = os.path.join(data, ARCHIVE_DIR)
    out = {}
    if not os.path.isdir(d):
        return []
    for fn in sorted(os.listdir(d)):
        if not re.match(r"^\d{4}-\d{2}\.jsonl$", fn) or (months is not None and fn[:7] not in months):
            continue
        with open(os.path.join(d, fn), encoding="utf-8", errors="replace") as f:
            for ln in f:
                try:
                    r = json.loads(ln)
                except ValueError:
                    continue
                if isinstance(r, dict) and r.get("id"):
                    out[r["id"]] = r
    return list(out.values())


def _month(data, t):
    return os.path.basename(archive_file(data, t))[:7]


def _same(a, t):
    """歸檔那一行跟 tasks.json 這一筆內容一樣（不看 archived_at）。"""
    if not isinstance(a, dict):
        return False
    strip = lambda r: json.dumps({k: v for k, v in r.items() if k != "archived_at"}, ensure_ascii=False, sort_keys=True)  # noqa: E731
    return strip(a) == strip(t)


def _latest(data, months):
    try:
        return {a["id"]: a for a in archive_read(data, months)}
    except OSError:
        return {}


def sweep(data, tasks, now=None):
    """改 tasks（呼叫端在鎖裡、之後要寫回）：結案還沒歸檔的先歸檔；結案超過 KEEP_HOURS 而且已歸檔的拿掉。回有沒有改。"""
    now = now or datetime.now().astimezone()
    changed = False
    for t in tasks:
        if isinstance(t, dict) and t.get("state") == "done" and not t.get("archived_at") and archive_append(data, t):
            changed = True
    old = [t for t in tasks if isinstance(t, dict) and t.get("state") == "done" and t.get("archived_at")
           and (_ts(t.get("closed_at")) or _ts(t.get("updated_at"))) and now - (_ts(t.get("closed_at")) or _ts(t.get("updated_at"))) > timedelta(hours=KEEP_HOURS)]
    if not old:
        return changed
    # 52842c0 重測退回：同一輪追加完才回讀（之前第一次讀就記住，後面才追加的會被當成讀不出）；
    # 而且要讀出「最新內容」（含 verified、結果）跟 tasks.json 這一筆一樣才拿掉。不一樣（之後的變動沒寫進去、或歸檔裡根本沒有）就補寫一行再回讀
    latest = _latest(data, sorted({_month(data, t) for t in old}))
    drop = set()
    for t in old:
        if not _same(latest.get(t.get("id")), t):
            if archive_append(data, t):
                changed = True
                latest.update(_latest(data, [_month(data, t)]))
            if not _same(latest.get(t.get("id")), t):
                archive_warn(data, "%s 結案超過 %d 小時，但歸檔裡讀不出這一筆的最新內容，先留在 tasks.json" % (t.get("id"), KEEP_HOURS))
                continue
        drop.add(id(t))
    if drop:
        tasks[:] = [t for t in tasks if id(t) not in drop]
        changed = True
    return changed


def archive_warn(data, text):
    """歸檔的警告：印到 stderr，並追加一行到 data\\tasks_archive\\_warn.log（不是 .jsonl，讀歸檔的不會讀到）。"""
    sys.stderr.write("警告：" + text + "\n")
    try:
        d = os.path.join(data, ARCHIVE_DIR)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "_warn.log"), "a", encoding="utf-8") as f:
            f.write("%s %s\n" % (L.now_ts(), text))
    except OSError:
        pass


def start_due(t, tasks, now=None, done_ids=None):
    """排定的工作該開始了嗎：有 start 就看時間到了沒；有 after 就看前一件結案了沒（tasks 裡是 done，或已經不在 tasks 裡＝歸檔走了）。"""
    now = now or datetime.now().astimezone()
    st = _ts(t.get("start_at"))
    if st and now < st:
        return False
    a = t.get("after")
    if a:
        prev = next((x for x in tasks if isinstance(x, dict) and x.get("id") == a), None)
        if prev is not None and prev.get("state") != "done":
            return False
        # 52842c0 重測退回：不在 tasks.json 的，要在歸檔裡查到已結案（done_ids，跨月）才算；查不到（或沒給）＝不知道，不開始
        if prev is None and (done_ids is None or a not in done_ids):
            return False
    return bool(st or a)


def after_done_ids(data, tasks):
    """排定的 --after 指到、但已經不在 tasks.json 的那幾件：在歸檔（全部月份）裡是已結案的 id。"""
    here = {x.get("id") for x in tasks if isinstance(x, dict)}
    need = {x.get("after") for x in tasks if isinstance(x, dict) and x.get("state") == "scheduled" and x.get("after")} - here
    if not need:
        return set()
    return {a["id"] for a in archive_read(data) if a.get("id") in need and a.get("state") == "done"}


def after_known(data, tasks, aid):
    """--after 指的那一件找得到嗎（tasks.json 裡，或歸檔裡任何月份）。"""
    return any(isinstance(x, dict) and x.get("id") == aid for x in tasks) or any(a.get("id") == aid for a in archive_read(data))


def promote(tasks, now_iso=None, done_ids=None):
    """排定的工作時間到了（或前一件結案）→ 進行中，updated_at 從這時起算（提醒、標紅都從開始那一刻算）。回變了幾筆。"""
    now_iso = now_iso or L.now_ts()
    n = 0
    for t in tasks:
        if isinstance(t, dict) and t.get("state") == "scheduled" and start_due(t, tasks, _ts(now_iso), done_ids):
            t["state"], t["updated_at"], t["started_at"] = "doing", now_iso, now_iso
            add_note(t, "排定的時間到了，開始", now_iso)
            n += 1
    return n


def verify(t, by, at):
    """驗收打綠勾（重測退回一、二）：要已結案、要有結果。
    誰能呼叫由呼叫端把關：只有網頁上本人登入、Cloudflare 簽章驗過的（mods/tasks/api.py）；指令列不能確認。
    52842c0 重測退回（總監 12-07）：done_by 只是自稱（格號來自環境變數，誰都能設），「做的人不能自己確認」對本人網頁登入的確認不適用，本人確認永遠有效。"""
    if t.get("state") != "done":
        raise TaskError("還沒標完成的不能確認")
    if not any(isinstance(r, dict) and r.get("value") for r in (t.get("results") or [])):
        raise TaskError("沒有「結果在哪」不能確認：請做的格子先補結果（update --result）")
    by = str(by or "")[:40]
    if not by or by == "本機":
        raise TaskError("確認要知道是誰（本人登入）")
    t["verified"] = {"by": by, "at": at}


def unverify(t, at, why):
    """綠勾之後內容被改（總監 12-07：綠勾後內容鎖住，要改得由本人重新確認）：退回未確認，舊的確認留在 verified_history。"""
    v = t.pop("verified", None)
    if not v:
        return
    hist = t.get("verified_history") if isinstance(t.get("verified_history"), list) else []
    t["verified_history"] = (hist + [dict(v, revoked_at=at, why=str(why)[:200])])[-20:]
    add_note(t, "本人確認之後內容被改（%s），退回未確認，要本人重新確認" % why, at)


def report(t, by, claimed, at, note, evidence):
    """指令列「回報已驗」（總監 12-07）：只是有人說驗過，不是驗收；不變綠勾、不算確認、不觸發任何綠勾才有的事。
    by：--by 自己填的名字，沒填就是這一格的格號或「本機」（格號來自環境變數，同樣沒驗證）；兩種都是 claimed＝True，畫面標「自稱」（12-07 總監）。
    做的人自己回報也收，記 same＝True，畫面寫明是同一人。"""
    if t.get("state") != "done":
        raise TaskError("還沒標完成的不能回報已驗")
    if is_green(t):
        raise TaskError("本人已經確認過（綠勾），內容鎖住，不再收回報")
    note, evidence = " ".join(str(note or "").split())[:300], str(evidence or "").strip()[:300]
    if not note or not evidence:
        raise TaskError("回報已驗要寫一句驗了什麼（--note）和證據路徑（--evidence）")
    by = str(by or "本機")[:40]
    t["reported"] = {"by": by, "claimed": bool(claimed), "at": at, "note": note, "evidence": evidence, "same": by == t.get("done_by")}
    add_note(t, "%s%s 回報已驗（未經本人確認）：%s" % (by, "（自稱）" if claimed else "", note), at)


def is_green(t):
    """綠勾＝已結案、有結果、有人確認（頁面與後端同一個判斷）。"""
    return (t.get("state") == "done" and bool((t.get("verified") or {}).get("by"))
            and any(isinstance(r, dict) and r.get("value") for r in (t.get("results") or [])))



# 12-08 總監派（本人 15:11：「我要怎麼樣讓它確定完成…我怎麼會知道我要填什麼值」）：「等你」的工作本人一下按掉。
# 只給網頁上本人登入、簽章驗過的人用（mods/tasks/api.py 把關）；不要求填「結果在哪」（那是給格子交件用的）。
BOSS_HOW = {"done": "我做完了", "drop": "這件不用了"}


def close_item(data, iid, why, at):
    """撤回這件工作在等的那張卡（還開著或已回答都撤；已撤的不動）。回 True＝這次撤了。呼叫端已拿著 DataLock。"""
    it = read_item(data, iid)
    if not it or it.get("status") == "closed":
        return False
    was = it.get("status")
    it.update(status="closed", closed_at=at, closed_by="本人按掉交辦", closed_note=str(why)[:200], updated=at)
    if was == "answered":
        it["closed_after_answer"] = True
    home = L.item_data(data, iid) or data   # 12-22：卡可能在第二窗的資料夾
    L.write_json(os.path.join(home, "items", iid + ".json"), it)
    return True


def close_linked_open(data, tid, at):
    """工作結案時（12-08 本人選「做這三項」）：用 --task 連到這件工作、還沒回（status＝open）的卡一律撤回。
    已回答、已撤回的不動。回撤掉的卡號清單。呼叫端已拿著 DataLock。"""
    out = []
    for d in [os.path.join(x, "items") for x in [data] + [s for _, s in L.split_windows(data)]]:   # 12-22：第二窗送的卡也算
        try:
            names = sorted(os.listdir(d))
        except OSError:
            continue
        for n in names:
            if not n.endswith(".json"):
                continue
            it = read_item(data, n[:-5])
            if not it or it.get("task") != tid or it.get("status") != "open":
                continue
            it.update(status="closed", closed_at=at, closed_by="工作結案自動撤回", closed_note="工作 %s 已結案，這張卡還沒回，自動撤回" % tid, updated=at)
            L.write_json(os.path.join(d, n), it)
            out.append(n[:-5])
    return out


def _sys_line(data, text, tid, op, at, task=None, **extra):
    L.append_window(data, task=task, rec={"id": L.new_id("s"), "at": at, "from": "system", "who": "系統", "kind": "task_" + op,
                                       "text": text + "這一行是系統自動寫的。", "data": dict({"task": tid, "op": "task_" + op}, **extra)})


def boss_close(data, tasks, t, how, who, at):
    """本人按「我做完了／這件不用了」：直接結案（boss_closed＝done/drop）、撤卡、該專案對話留一行。呼叫端拿著鎖、之後寫回 tasks.json。
    回 {"closed_item": 卡號或 ""}。"""
    if how not in BOSS_HOW:
        raise TaskError("不認得的按法")
    if t.get("state") != "waiting_zhi":
        raise TaskError("這件已經不是在等你（%s），請重新整理" % STATE_ZH.get(t.get("state"), t.get("state")))
    iid = t.get("waiting_item") or ""
    closed = bool(iid) and close_item(data, iid, "本人在交辦按了「%s」" % BOSS_HOW[how], at)
    add_note(t, "%s 按了「%s」，結案%s" % (who, BOSS_HOW[how], "；那張卡已撤回" if closed else ""), at)
    t.update(state="done", closed_at=at, updated_at=at, done_by=who, boss_closed=how)
    _sys_line(data, "〔交辦〕%s 按了「%s」：%s（工作 %s）%s。" % (who, BOSS_HOW[how], " ".join(str(t.get("title") or "").split())[:80], t.get("id"),
              "，對應的卡 %s 已撤回" % iid if closed else ""), t.get("id"), "boss_" + how, at, task=t, item=iid if closed else "")
    return {"closed_item": iid if closed else ""}


def boss_move(project, tid, to_project, who):
    """本人按「移到別的專案」：同一個 id 搬到目標專案的 tasks.json，仍是等你；原本那張卡在舊專案，撤回、清掉 waiting_item。
    兩邊對話各留一行。兩個專案依路徑排序上鎖（跟 assign 一樣）。回搬過去的那一筆。"""
    src_p, dst_p = _norm(project), _norm(to_project)
    if not dst_p or dst_p == src_p:
        raise TaskError("要選另一個專案")
    src, dst = L.data_dir(src_p), L.data_dir(dst_p)
    if os.path.normcase(os.path.realpath(src)) == os.path.normcase(os.path.realpath(dst)):
        raise TaskError("要選另一個專案")
    first, second = sorted([src, dst], key=lambda x: os.path.normcase(os.path.realpath(x)))
    with L.DataLock(first):
        with L.DataLock(second):
            tasks = load(os.path.join(src, "tasks.json"))
            t = next((x for x in tasks if isinstance(x, dict) and x.get("id") == tid), None)
            if t is None:
                raise TaskError("找不到這件工作（可能已經收進歸檔）")
            if t.get("state") != "waiting_zhi":
                raise TaskError("這件已經不是在等你（%s），請重新整理" % STATE_ZH.get(t.get("state"), t.get("state")))
            dtasks = load(os.path.join(dst, "tasks.json"))
            if any(isinstance(x, dict) and x.get("id") == tid for x in dtasks):
                raise TaskError("目標專案已經有同一個編號的工作")
            at = L.now_ts()
            iid = t.pop("waiting_item", "") or ""
            closed = bool(iid) and close_item(src, iid, "本人把這件交辦移到 %s" % dst_p, at)
            t.pop("synced_item", None)
            add_note(t, "%s 從 %s 移到 %s%s" % (who, src_p, dst_p, "；原本那張卡已撤回" if closed else ""), at)
            t.update(updated_at=at, moved_from=src_p, moved_at=at)
            dtasks.append(t)
            L.write_json(os.path.join(dst, "tasks.json"), dtasks)
            L.write_json(os.path.join(src, "tasks.json"), [x for x in tasks if x is not t])
            title = " ".join(str(t.get("title") or "").split())[:80]
            _sys_line(src, "〔交辦〕%s 把「%s」（工作 %s）移到別的專案%s。" % (who, title, tid, "，對應的卡 %s 已撤回" % iid if closed else ""),
                      tid, "boss_move", at, task=t, item=iid if closed else "")
            _sys_line(dst, "〔交辦〕%s 把「%s」（工作 %s）從別的專案移過來，還是在等你。" % (who, title, tid), tid, "boss_move_in", at, task=t)
    return t

def all_projects():
    return [p["path"] for p in L.site_projects()] if hasattr(L, "site_projects") else []


def mine(pane):
    """所有專案裡交給這一格、還沒結案的。回 [(專案, 工作)]。"""
    out = []
    for p in all_projects():
        try:
            data = L.data_dir(p)
        except SystemExit:
            continue
        for t in load(os.path.join(data, "tasks.json")):
            if isinstance(t, dict) and t.get("pane") == pane and t.get("state") not in ("done", "todo"):
                out.append((p, t))
    return out


def _norm(p):
    return str(p or "").replace("\\", "/").strip("/")


DIRECTOR = "總監"   # 不送的提醒改寫進這個專案的對話（總監的監看會收到）；也用來在角色表認出總監那一格
ROLES = os.environ.get("CONSOLE_ROLES") or os.path.join(os.path.expanduser("~"), "Tools", "herdr", "restore", "roles.json")
PANE_IN = re.compile(r"\bw\w+:p\w+\b")


def roles():
    """角色表（Herdr 的 roles.json：格號 → project、boss…）；讀不到回 {}（呼叫端一律當「上級鏈到不了總監」，寧可不送）。"""
    try:
        with open(ROLES, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def director_panes(r=None):
    """總監那一格：角色表裡 consoleProject＝總監、上級不是任何一格（直接對本人）的。不寫死格號。"""
    r = roles() if r is None else r
    return {k for k, v in r.items() if isinstance(v, dict) and v.get("consoleProject") == DIRECTOR and not PANE_IN.search(str(v.get("boss") or ""))}


def pane_ok(pane, r=None):
    """總監 12-07：提醒只送給「上級鏈會到企劃總監」的格。照 boss 欄裡寫的格號一路往上找，到得了總監那一格才算；
    上級是本人（boss 沒有格號）、角色表沒登記、繞圈、讀不到，一律不算。"""
    r = roles() if r is None else r
    top, seen = director_panes(r), set()
    while pane and pane not in seen:
        if pane in top:
            return True
        seen.add(pane)
        v = r.get(pane)
        m = PANE_IN.search(str(v.get("boss") or "")) if isinstance(v, dict) else None
        pane = m.group(0) if m else None
    return False


def private_projects(r=None):
    """原話不外顯、提醒不送的專案：projects.json 標了 quote_private 的（有就尊重，不是必要條件），
    加上角色表裡登記了格、但沒有任何一格的上級鏈到得了總監的（本人直接對接的專案）。
    角色表的 project／consoleProject 對 projects.json 的 path 或 name。
    角色表讀不到或是空的（例如精靈正在改寫 roles.json）：判斷不了誰直接對接本人，一律當成全部不外顯（12-07 總監：寧可少顯示）；
    送字那邊同樣是一律不送，兩邊一致。"""
    r = roles() if r is None else r
    sp = L.site_projects()
    if not any(isinstance(v, dict) for v in (r or {}).values()):
        # 12-10 OSS（程式格二，最小版開源）：工作頁模式是一個人在自己電腦用、沒有角色表也沒有「本人直接對接」這回事；
        # 只把 projects.json 明寫 quote_private 的當不外顯。Herdr、橋樑模式照舊（讀不到角色表＝全部不外顯）。
        if _cfg.pane_backend() == "jobs":
            return sorted({_norm(p["path"]) for p in sp if p.get("quote_private")})
        return sorted({_norm(p["path"]) for p in sp})
    out = {_norm(p["path"]) for p in sp if p.get("quote_private")}
    by = {}
    for k, v in r.items():
        if not isinstance(v, dict):
            continue
        for nm in {v.get("project"), v.get("consoleProject")} - {None, ""}:
            by.setdefault(str(nm), []).append(k)
    for p in sp:
        panes = by.get(_norm(p["path"]), []) + by.get(str(p.get("name") or ""), [])
        if panes and not any(pane_ok(x, r) for x in panes):
            out.add(_norm(p["path"]))
    # 12-22：對話欄第二窗（split 子項）是上層專案那一頁的一部分：一律不外顯，不管那一筆有沒有標 quote_private
    out |= {_norm(p["path"]) for p in sp if "split" in p}
    return sorted(out)


def pane_private(project, pane):
    """這一格不送字（總監 12-07）：上級鏈到不了總監，或工作屬於不外顯的專案。不送的改送總監。"""
    r = roles()
    return not pane_ok(pane, r) or _norm(project) in private_projects(r)


def redirect_director(project, t, why):
    """不送進格子，改在總監專案的對話寫一行；不帶標題與原話（那種專案的內容不外顯），只給專案、工作編號、格號。
    寫成功回 True；總監專案找不到或寫不進去回 False（呼叫端照舊寫進這個專案自己的對話）。"""
    try:
        d = L.data_dir(DIRECTOR)
    except SystemExit:
        return False
    try:
        _redirect_line(d, project, t, why)
    except OSError:
        return False
    return True


def _redirect_line(d, project, t, why):
    L.append_line(d, "chat.jsonl", {
        "id": L.new_id("s"), "at": L.now_ts(), "from": "system", "who": "系統", "kind": "nudge",
        # 總監 12-07：退回時不帶內文（不寫專案名、標題、原話），只說有一筆工作要更新
        "text": "[交辦提醒] 有一筆交辦工作要更新（工作 %s，格 %s）。這一格的上級不經總監，照規定不直接送字，請總監轉達。這一行是系統自動寫的。"
                % (t.get("id"), t.get("pane") or "-"),
        "data": {"task": t.get("id"), "project": _norm(project), "op": "task_redirect"}})


# ---- 12-08 交辦清單自動跟著事實走（本人 11:26／11:28，總監派）----
UNOWNED_MIN = 120   # 未交辦又沒有負責人，開單滿這麼多分鐘提醒總監一次


def answer_text(item):
    """卡片上本人的回答寫成一句（照伺服器五種卡：ask、doc、images、pick、multi）：
    選項卡「選「…」，補充：…」；文件卡「通過／要改／看完了，補充：…」；審圖卡「可以 1、2；不行 3」；選圖卡「選 …」；逐題卡每題一段。"""
    one = lambda s: " ".join(str(s or "").split())
    bits = []
    typ = item.get("type")
    imgs = item.get("images") if isinstance(item.get("images"), list) else []
    if item.get("choice_text"):
        bits.append("選「%s」" % item["choice_text"])
    elif isinstance(item.get("answers"), list):
        for i, a in enumerate(item["answers"], 1):
            if isinstance(a, dict) and (a.get("choice_text") or a.get("text")):
                bits.append("%d.%s" % (i, (a.get("choice_text") or "") + ("／" + one(a["text"]) if a.get("text") and a.get("choice_text") else one(a.get("text")))))
    elif typ == "pick":
        lb = item.get("choice_labels") or []
        bits.append("選 " + "、".join(map(str, lb)) if lb else "都不選")
    elif typ == "images":
        g = [(k, [str(n + 1) for n, im in enumerate(imgs) if isinstance(im, dict) and im.get("ok") is v]) for k, v in (("可以", True), ("不行", False), ("未表態", None))]
        bits.append("；".join("%s %s" % (k, "、".join(v)) for k, v in g if v) or "沒有圖")
    elif item.get("verdict"):
        bits.append({"pass": "通過", "revise": "要改", "fail": "退回"}.get(item["verdict"], str(item["verdict"])))
    elif typ == "doc":
        bits.append("看完了")
    if typ in ("images", "pick"):
        bits += ["第 %d 張留言：%s" % (n + 1, one(im["note"])) for n, im in enumerate(imgs) if isinstance(im, dict) and im.get("note")]
    for k in ("choice_note", "comment", "overall"):
        if item.get(k):
            bits.append("補充：" + one(item[k]))
            break
    return "，".join(bits) or "已回覆（卡上沒有選項或留言）"


def read_item(data, iid):
    if not isinstance(iid, str) or not re.fullmatch(r"[\w.-]+", iid):
        return None
    try:
        p = os.path.join(data, "items", iid + ".json")
        if not os.path.isfile(p):   # 12-22：第二窗那一格送的卡存在它自己的資料夾
            p = os.path.join(L.item_data(data, iid) or data, "items", iid + ".json")
        with open(p, encoding="utf-8") as f:
            it = json.load(f)
    except (OSError, ValueError):
        return None
    return it if isinstance(it, dict) else None


OLD_REPLY_MIN = 10   # 分鐘。回答和改回等你差不到這麼久：可能是那一格還不知道就改了，當成新回覆


def old_reply(t, iid, it):
    """等你的工作還連著答過的舊卡：是不是早就收過的舊回覆。要兩個都成立才算，其他都當新的（寧可多記、不能漏）：
    伺服器回答當下已記過這張卡（replied_item），而且比改回等你早 OLD_REPLY_MIN 分鐘以上。"""
    if t.get("replied_item") != iid:
        return False
    a, w = _ts(it.get("answered_at")), _ts(t.get("waiting_since") or t.get("updated_at"))
    return bool(a and w) and (w - a).total_seconds() >= OLD_REPLY_MIN * 60


def sync_replied(data, tasks, now_iso=None):
    """任務在等的那張卡（waiting_item）本人已回答：等你→「已回覆，等這格接手」，回答寫進進度。
    伺服器回答當下已會改 state（沒寫回答內容），這裡補內容，也補救伺服器沒改到的（例如之後又被改回等你）。
    每張卡只同步一次（記在 synced_item），之後有人刻意改回等你就不再動。不結案。回傳改到的 [(工作, 卡, 回答)]。
    12-31（本人同意）：改回等你以前就答過、伺服器當下也記過的舊回覆不再記、不改狀態（old_reply）。"""
    now_iso = now_iso or L.now_ts()
    out = []
    for t in tasks:
        if not isinstance(t, dict) or t.get("state") not in ("waiting_zhi", "replied"):
            continue
        iid = t.get("waiting_item")
        if not iid or t.get("synced_item") == iid:
            continue
        if t.get("state") == "replied" and t.get("replied_item") not in (None, iid):
            continue
        it = read_item(data, iid)
        if not it or it.get("status") != "answered":
            continue
        if t.get("state") == "waiting_zhi" and old_reply(t, iid, it):
            continue
        ans = answer_text(it)
        if t.get("state") == "waiting_zhi":
            t.update(state="replied", updated_at=now_iso, replied_at=it.get("answered_at") or now_iso, replied_item=iid)
        add_note(t, "%s 回覆（%s）：%s" % (_owner(), tkmd(it.get("answered_at")), ans), now_iso)
        t["synced_item"] = iid
        out.append((t, iid, ans))
    return out


def tkmd(s):
    d = _ts(s)
    return d.strftime("%m-%d %H:%M") if d else "時間不明"


def unowned_due(tasks, now=None):
    """未交辦（todo）又沒有負責人、開單滿 UNOWNED_MIN 分鐘、還沒提醒過的。
    總監 12-08：只提沒人負責的；已有負責人（owner）或負責格（pane）的、格子自己記的（by_pane）都不提。"""
    now = now or time.time()
    out = []
    for t in tasks:
        if (not isinstance(t, dict) or t.get("state") != "todo" or str(t.get("owner") or "").strip() or str(t.get("pane") or "").strip()
                or str(t.get("by_pane") or "").strip() or t.get("unowned_nudged")):
            continue
        d = _ts(t.get("opened_at"))
        if d and now - d.timestamp() >= UNOWNED_MIN * 60:
            out.append(t)
    return out


def unowned_line(project, ts, private):
    """寫進總監專案對話的一行；不外顯的專案只給編號。"""
    if private:
        body = "、".join(t.get("id") for t in ts)
    else:
        body = "；".join("%s「%s」" % (t.get("id"), " ".join(str(t.get("title") or "").split())[:60]) for t in ts)
    return ("[交辦提醒] %s 有 %d 件未交辦超過 %d 小時還沒有負責人：%s。請指派（console_task.py assign）或撤掉。這一行是系統自動寫的。"
            % ("某個不外顯的專案" if private else _norm(project), len(ts), UNOWNED_MIN // 60, body))


DIGEST_HOUR = 9          # 每天這個鐘點之後的第一輪送一次（不新增排程，靠 console_nudge 每分鐘那一輪）
DIGEST_STALE_H = 24      # 未結案、這麼多小時沒更新的列進清單
DIGEST_LIST_MAX = 10     # 一則最多列幾件，其餘寫「另 N 件」


def digest_due(data, tasks, now=None, dry=False):
    """今天該不該送每日清單、要列哪些：回 (今天日期字串或 None, [工作])。None＝還沒到鐘點或今天送過了。
    列：沒結案（不是 done）、不是還沒開始的排定、最後更新（沒有就開單）超過 DIGEST_STALE_H 小時的。不結案、不改工作。"""
    now = now or time.time()
    lt = time.localtime(now)
    day = time.strftime("%Y-%m-%d", lt)
    if lt.tm_hour < DIGEST_HOUR:
        return None, []
    mark = os.path.join(data, "task_digest.json")
    if not os.path.isfile(mark):
        # 第一次（剛上線）：只記今天、不送，從明天 09:00 開始（免得上線當下一口氣送進每一格）
        if not dry:
            digest_mark(data, day, 0)
        return None, []
    try:
        with open(mark, encoding="utf-8") as f:
            if (json.load(f) or {}).get("date") == day:
                return None, []
    except (OSError, ValueError, AttributeError):
        pass
    out = []
    for t in tasks:
        if not isinstance(t, dict) or t.get("state") in ("done", "scheduled", "unclaimed", "hold"):   # unclaimed：還沒人接的另外催一次，不進每日清單
            continue
        d = _ts(t.get("updated_at")) or _ts(t.get("opened_at"))
        if d and now - d.timestamp() > DIGEST_STALE_H * 3600:
            out.append(t)
    out.sort(key=lambda t: (_ts(t.get("updated_at")) or _ts(t.get("opened_at"))).timestamp())
    return day, out


def digest_mark(data, day, n):
    L.write_json(os.path.join(data, "task_digest.json"), {"date": day, "at": L.now_ts(), "listed": n})


def digest_text(ts, now=None, private=False, project=""):
    """一則清單的字。private：不外顯的專案只給編號（送總監時用）。"""
    now = now or time.time()
    rows = []
    for t in ts[:DIGEST_LIST_MAX]:
        d = _ts(t.get("updated_at")) or _ts(t.get("opened_at"))
        days = int((now - d.timestamp()) // 86400)
        age = "%d 天沒更新" % days if days >= 1 else "超過 %d 小時沒更新" % DIGEST_STALE_H
        st = STATE_ZH.get(t.get("state"), t.get("state") or "")
        rows.append(("%s（%s，%s）" % (t.get("id"), st, age)) if private else
                    ("%s「%s」（%s，%s）" % (t.get("id"), " ".join(str(t.get("title") or "").split())[:50], st, age)))
    more = "；另 %d 件" % (len(ts) - DIGEST_LIST_MAX) if len(ts) > DIGEST_LIST_MAX else ""
    where = ("某個不外顯的專案" if private else _norm(project)) + " " if project else ""
    return ("[交辦每日清單] %s有 %d 件沒結案、超過 %d 小時沒更新：%s%s。還在做就 update --note 報進度；做完用 done；不做了或卡住也請更新狀態。"
            "系統不會自動結案。這一行是系統自動送的。" % (where, len(ts), DIGEST_STALE_H, "；".join(rows), more))


def migrate(project, alias=None, dry=False):
    """舊資料補欄位（只補沒有的，不改舊欄位）：said（標題括號的時間；對得到唯一一則本人訊息才補 chat_id 與原文）、pane（owner 照對照表）。
    回 {"all","said","said_chat","pane","miss_said":[...],"miss_pane":[...]}。"""
    alias = alias or {}
    data = L.data_dir(project)
    path = os.path.join(data, "tasks.json")
    rx = said_re()
    with L.DataLock(data):
        tasks = load(path)
        owner_lines = []
        cp = os.path.join(data, "chat.jsonl")
        if os.path.isfile(cp):
            with open(cp, encoding="utf-8", errors="replace") as f:
                for ln in f:
                    try:
                        r = json.loads(ln)
                    except ValueError:
                        continue
                    if isinstance(r, dict) and is_owner_line(r):
                        owner_lines.append(r)
        rep = {"all": 0, "said": 0, "said_chat": 0, "pane": 0, "miss_said": [], "miss_pane": []}
        for t in tasks:
            if not isinstance(t, dict):
                continue
            rep["all"] += 1
            if not t.get("said"):
                m = rx.search(t.get("title") or "")
                if t.get("msg"):
                    s = said_of(data, t["msg"])
                    if s:
                        t["said"] = s
                        rep["said"] += 1
                        rep["said_chat"] += 1
                elif m:
                    mo, dd, hh, mi = (int(x) for x in m.groups())
                    year = str(t.get("opened_at") or L.now_ts())[:4]
                    key = "%s-%02d-%02dT%02d:%02d" % (year, mo, dd, hh, mi)
                    hits = [r for r in owner_lines if str(r.get("at", "")).startswith(key)]
                    # 總監 12-07：對得到唯一一則本人（auth＝cf）的話才記成本人說的；對不到的只記時間，by 留空，畫面不寫「你說的」
                    s = {"at": key, "by": "", "from_title": True}
                    if len(hits) == 1:
                        s.update(by=_owner(), chat_id=hits[0].get("id"), quote=" ".join(str(hits[0].get("text") or "").split())[:200])
                        rep["said_chat"] += 1
                    t["said"] = s
                    rep["said"] += 1
                else:
                    rep["miss_said"].append(t.get("id"))
            if not t.get("pane"):
                own = (t.get("owner") or "").strip()
                pane = next((p for a, p in sorted(alias.items(), key=lambda kv: -len(kv[0])) if a and a in own), None)
                if pane and PANE_RE.match(pane):
                    t["pane"] = pane
                    rep["pane"] += 1
                else:
                    rep["miss_pane"].append(own or "（空）")
        if not dry:
            L.write_json(path, tasks)
    return rep


def asked(t):
    """本人按了「問一下進度」、之後還沒更新過的：在 mine 那一行最後標出來。"""
    a, u = _ts(t.get("asked_at")), _ts(t.get("updated_at")) or _ts(t.get("opened_at"))
    return "\t在問進度（%s）" % str(t["asked_at"])[5:16].replace("T", " ") if a and (not u or a > u) else ""


def main_mine(argv):
    ap = argparse.ArgumentParser(prog="console_task.py mine", description="列出交給這一格、還沒結案的工作（所有專案）")
    ap.add_argument("--pane", default=os.environ.get("HERDR_PANE_ID", ""))
    a = ap.parse_args(argv)
    if not a.pane or not PANE_RE.match(a.pane):
        sys.exit("不知道是哪一格：加 --pane 格號（例 w1:p1）")
    rows = mine(a.pane)
    if not rows:
        print("%s 手上沒有還沒結案的工作" % a.pane)
    for p, t in rows:
        print("%s\t%s\t%s\t%s\t更新於 %s\t預計 %s\t%s" % (p, t.get("id"), STATE_ZH.get(t.get("state"), t.get("state")), t.get("title"),
                                                     ago(t.get("updated_at")), t.get("eta") or "-", (t.get("note") or "") + asked(t)))


class _Say:
    """console_asks 丟的 TaskError 印成一句話就結束。（這支當主程式跑時是 __main__，那邊的 TaskError 是另一份類別，所以看名字）"""

    def __enter__(self):
        return self

    def __exit__(self, kind, e, tb):
        if kind is not None and kind.__name__ == "TaskError":
            sys.exit(str(e))
        return False


def main_review_list(projects):
    """印待複查的幾則；沒指定專案就印全部給看的專案。"""
    import console_asks
    n = 0
    for p in projects or [p["path"] for p in L.site_projects() if not p.get("archived") and console_asks.may_review(p["path"])]:
        with _Say():
            rows = console_asks.review_list(p)
        for r in rows:
            n += 1
            print("【%s】%s　%s\n原話：%s" % (r["project"], r["msg"], tkmd(r["at"]), r["text"]))
            for i, t, st, told in r["rows"]:
                print("  已列：%s　%s（%s）" % (i, t, st))
                for x in told:
                    print("      %s" % x)
            print("  寫回：python console_task.py %s review %s --none　或　--add \"漏掉的那一段原話\"（可重複）\n" % (r["project"], r["msg"]))
    print("待複查 %d 則" % n)


def main():
    L.utf8_stdout()
    if sys.argv[1:] == ["review-list"]:
        return main_review_list([])
    if sys.argv[1:2] == ["mine"]:
        return main_mine(sys.argv[2:])
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    sub = ap.add_subparsers(dest="cmd", required=True)
    o = sub.add_parser("open")
    o.add_argument("title")
    o.add_argument("--msg", default="")
    o.add_argument("--owner", default="主企劃")
    o.add_argument("--eta", default="")
    o.add_argument("--note", default="")
    o.add_argument("--state", choices=OPEN_STATES, default="doing")
    o.add_argument("--pane", default="")
    o.add_argument("--said-by", dest="said_by", default="")
    o.add_argument("--start", default="")
    o.add_argument("--after", default="")
    o.add_argument("--due", default="", help="期限：YYYY-MM-DD HH:MM、MM-DD、HH:MM、今天 18:00；有期限的過了期限才提醒、亮紅")
    u = sub.add_parser("update")
    u.add_argument("id")
    u.add_argument("--title")
    u.add_argument("--note")
    u.add_argument("--eta")
    u.add_argument("--state", choices=OPEN_STATES)
    u.add_argument("--owner")
    u.add_argument("--kind", choices=KINDS, help="試玩回饋交辦的工作：主企劃判斷要改程式還是改規格（回饋卡照這個顯示）")
    u.add_argument("--pane")
    u.add_argument("--start")
    u.add_argument("--after")
    u.add_argument("--result", action="append", default=[])
    u.add_argument("--due", help="改期限；寫「無」清掉")
    for name in ("done", "close"):
        d = sub.add_parser(name)
        d.add_argument("id")
        d.add_argument("--note")
        d.add_argument("--kind", choices=KINDS)
        d.add_argument("--result", action="append", default=[])
    sk = sub.add_parser("skip", help="本人講的這句不用做（自動列入的那幾筆）")
    sk.add_argument("id")
    sk.add_argument("--why", required=True, help="為什麼不用做（本人看得到）")
    sp = sub.add_parser("split", help="本人的一則話拆成幾件")
    sp.add_argument("id")
    sp.add_argument("--part", action="append", default=[], help="標題 | 誰做 | 格號 | 原話片段（後三格可以不寫）；可重複")
    hd = sub.add_parser("hold", help="本人說先等等：停著，不催不標紅")
    hd.add_argument("id")
    hd.add_argument("--quote", required=True, help="本人說先等等的那句話")
    ss = sub.add_parser("steps", help="設步驟；「本人:」開頭的要本人打勾")
    ss.add_argument("id")
    ss.add_argument("--step", action="append", default=[])
    st = sub.add_parser("step", help="現在這一步做完、往下一步")
    st.add_argument("id")
    st.add_argument("--note", default="", help="這一步做了什麼；沒填結果時，打勾卡上寫這句")
    st.add_argument("--result", action="append", default=[], help="結果在哪，種類:值 或 種類:值 | 說明；可重複（停到打勾以後就不能改）")
    bk = sub.add_parser("back", help="本人在卡上回過話、還沒打勾：把這一步收回重做")
    bk.add_argument("id")
    bk.add_argument("--why", required=True)
    sub.add_parser("review-list", help="待複查的幾則（便利貼判讀格）")
    rv = sub.add_parser("review", help="寫回複查結果")
    rv.add_argument("msg")
    rv.add_argument("--none", action="store_true", help="看過了，沒有漏")
    rv.add_argument("--add", action="append", default=[], help="漏掉的那一段原話（照抄）；可重複")
    v = sub.add_parser("verify", help="回報已驗（不是確認；綠勾只收本人網頁登入按的確認）")
    v.add_argument("id")
    v.add_argument("--by", default="", help="自己填的名字，畫面標「自稱」；不填用這一格的格號")
    v.add_argument("--note", default="", help="一句驗了什麼（必填）")
    v.add_argument("--evidence", default="", help="證據路徑或網址（必填）")
    mg = sub.add_parser("migrate", help="舊資料補 said、pane（只補沒有的）")
    mg.add_argument("--alias", default="", help="owner→格號 的 JSON 對照檔")
    mg.add_argument("--dry-run", action="store_true")
    sub.add_parser("list")
    gd = sub.add_parser("guess-due", help="舊資料補一次：從「預計」猜期限（標「猜的」）、等你的補開始等的時間")
    gd.add_argument("--dry-run", action="store_true")
    n = sub.add_parser("note", help="開發者待辦：記一筆（未交辦）")
    n.add_argument("title")
    n.add_argument("--for", dest="for_project", default="")
    n.add_argument("--by", default="")
    g = sub.add_parser("assign", help="開發者待辦：交給專案或某一格（同一個 id）")
    g.add_argument("id")
    g.add_argument("--to", required=True)
    g.add_argument("--owner", default="")
    a = ap.parse_args()
    if a.cmd == "close":
        a.cmd = "done"
    if a.cmd == "review-list":
        return main_review_list([a.project])
    if a.cmd == "review":
        if a.none == bool(a.add):
            sys.exit("--none（沒有漏）和 --add（漏掉的原話）要擇一")
        import console_asks
        with _Say():
            ids = console_asks.review(a.project, a.msg, a.add, L.now_ts())
        print("%s：已複查，%s" % (a.msg, "新增 %d 件還沒人接：%s" % (len(ids), "、".join(ids)) if ids else "沒有漏"))
        return
    if a.cmd == "migrate":
        alias = {}
        if a.alias:
            with open(a.alias, encoding="utf-8-sig") as f:
                alias = json.load(f)
            if not isinstance(alias, dict):
                sys.exit("對照檔要是 {\"owner 裡的字\": \"格號\"}")
        r = migrate(a.project, alias, a.dry_run)
        print("%s共 %d 筆；補原話時間 %d 筆（連得到對話 %d 筆）；補格子 %d 筆；抽不到原話時間 %d 筆；owner 對不到格子 %d 筆" % (
            "（試跑，沒寫）" if a.dry_run else "", r["all"], r["said"], r["said_chat"], r["pane"], len(r["miss_said"]), len(r["miss_pane"])))
        return
    if a.cmd in ("note", "assign"):
        try:
            if a.cmd == "note":
                t = note_add(a.project, a.title, a.for_project, a.by, os.environ.get("HERDR_PANE_ID", ""))
                print("%s：已記進開發者待辦（未交辦）" % t["id"])
            else:
                t = assign(a.project, a.id, a.to, a.owner)
                print("%s：已交給 %s（%s），%s" % (t["id"], a.to, t["owner"], STATE_ZH.get(t["state"], t["state"])))
        except TaskError as e:
            sys.exit(str(e))
        return
    data = L.data_dir(a.project)
    path = os.path.join(data, "tasks.json")

    if a.cmd == "guess-due":
        with L.DataLock(data):
            tasks = load(path)
            n, w = guess_all(tasks, L.now_ts())
            if not a.dry_run and (n or w):
                L.write_json(path, tasks)
        print("%s從預計猜到期限 %d 筆（標「猜的」）；等你的補開始等的時間 %d 筆" % ("（試跑，沒寫）" if a.dry_run else "", n, w))
        return

    if a.cmd == "list":
        rows = [t for t in load(path) if isinstance(t, dict) and t.get("state") != "done"]
        if not rows:
            print("沒有未結案的任務")
        for t in rows:
            print("%s\t%s\t%s\t%s\t交代後 %s\t更新於 %s\t預計 %s\t%s" % (
                t.get("id"), STATE_ZH.get(t.get("state"), t.get("state")), t.get("owner", ""), t.get("title"),
                ago(t.get("opened_at")).replace("前", ""), ago(t.get("updated_at")), t.get("eta") or "-", t.get("note") or "") + ("	期限 %s%s" % (str(t["due"])[5:16].replace("T", " "), "（猜的）" if t.get("due_guess") else "") if t.get("due") else ""))
            if isinstance(t.get("detail"), str) and t["detail"].strip():  # 模組交辦的完整指令（對話裡只有一行）
                print("".join("\t" + s + "\n" for s in t["detail"].strip().splitlines()), end="")
        return

    try:
        results = [parse_result(x) for x in (getattr(a, "result", None) or [])]
        start = parse_start(a.start) if getattr(a, "start", None) else None
        due_v = parse_due(a.due) if getattr(a, "due", None) is not None and (a.cmd == "update" or a.due) else None
    except TaskError as e:
        sys.exit(str(e))
    for k in ("pane",):
        v = getattr(a, k, None)
        if v and not PANE_RE.match(v):
            sys.exit("格號格式不對：%s（例 w1:p1）" % v)
    with L.DataLock(data):
        tasks = load(path)
        now = L.now_ts()
        if a.cmd == "open":
            if is_owner(a.owner):  # 工作單 16（本人 12-04 16:00）：交給本人的就是在等本人，不算這格拖延
                a.state = "waiting_zhi"
            if a.state == "scheduled" and not (start or a.after):
                sys.exit("排定要配 --start 時間或 --after 前一件的 id")
            if a.after and not after_known(data, tasks, a.after):
                sys.exit("找不到前一件：%s（要在同一個專案；tasks.json 與歸檔都沒有）" % a.after)
            if a.said_by and owner_word(a.said_by):
                # 52842c0 重測退回（總監 12-07）：「你說的」只能來自對得到、簽章驗過的本人那一則（--msg），指令列參數不能指定
                sys.exit("--said-by 不能填本人（%s）：本人說的要用 --msg 對到那一則話" % a.said_by)
            t = {"id": L.new_id("t"), "title": " ".join(a.title.split()), "msg": a.msg, "owner": a.owner, "state": a.state,
                 "eta": a.eta, "note": a.note, "opened_at": now, "updated_at": now, "closed_at": None}
            if a.note:
                t["notes"] = [{"at": now, "text": " ".join(a.note.split())[:500]}]
            if a.pane:
                t["pane"] = a.pane
            if a.msg:
                s = said_of(data, a.msg, a.said_by)
                if s:
                    t["said"] = s
                else:
                    print("提醒：對話裡找不到 %s，原話連不回去（工作照開）" % a.msg, file=sys.stderr)
            elif a.said_by:
                t["said"] = {"at": now, "by": a.said_by[:40]}
            if start:
                t["start_at"] = start
            if a.after:
                t["after"] = a.after
            if due_v:
                set_due(t, due_v)
            row = None
            if a.msg and any(isinstance(x, dict) and x.get("state") == "unclaimed" and x.get("msg") == a.msg for x in tasks):
                import console_asks
                row = console_asks.take_open(tasks, t, now)   # 01-02：那則話有「還沒人接」的那一筆就接那一筆
                console_asks.ensure(row, now)
            if row is None:
                tasks.append(t)
            else:
                t = row
            mark_waiting(t, now)
            out = t["id"]
        elif a.cmd == "update":
            t = find(tasks, a.id)
            if t.get("state") == "done":
                # 重測退回一：結案時沒填結果的，做的格子可以補結果（只收 --result 與 --note），補完才能被確認變綠勾
                only_res = results and all(v is None for v in (a.title, a.eta, a.state, a.owner, a.kind, a.pane, a.after, a.start))
                if not only_res:
                    sys.exit("這筆已經結案；要重開請用 open 新開一筆（結案後只能用 --result 補結果）")
                was_green, before = is_green(t), json.dumps([t.get("results"), t.get("notes")], ensure_ascii=False, sort_keys=True)
                try:
                    add_results(t, results)
                except TaskError as e:
                    sys.exit(str(e))
                if a.note is not None and a.note.strip():
                    add_note(t, a.note, now)
                reverted = was_green and json.dumps([t.get("results"), t.get("notes")], ensure_ascii=False, sort_keys=True) != before
                if reverted:   # 總監 12-07：綠勾後內容鎖住；改了就退回未確認並留紀錄，要本人重新確認
                    unverify(t, now, "補了結果")
                # 52842c0 重測退回：已歸檔的要追加一行；寫不進去就回錯、tasks.json 不動（不然 24 小時後收走時這次的變動就不見了）
                if t.get("archived_at") and not archive_append(data, t):
                    sys.exit("歸檔寫不進去，這次沒有補成（tasks.json 沒動）；請稍後再試")
                out = "%s：已補結果（%d 項）%s" % (t["id"], len(t["results"]), "；本人確認過的已退回未確認，要本人重新確認" if reverted else "")
                promote(tasks, now, after_done_ids(data, tasks))
                sweep(data, tasks)
                L.write_json(path, tasks)
                print(out)
                return
            if t.get("state") == "todo" and a.state is None:
                sys.exit("這筆還在開發者待辦、沒交辦；要交辦用 assign <id> --to 專案")
            was_new = t.get("state") == "unclaimed"
            stuck = False
            if t.get("steps") or t.get("hold") or t.get("ask"):   # 01-02：停在等本人打勾的，格子不能自己改成做中
                import console_asks
                with _Say():
                    later = []
                    console_asks.ensure(t, now)
                    if console_asks.settle(a.project, data, [t], now, later):   # 本人剛在卡上回了：先套上，這次的 update 請再跑一次
                        L.write_json(path, tasks)
                        console_asks.flush(later)
                        sys.exit("%s 剛在卡上回了，或步驟剛停到等打勾，已經套上（現在：%s）。看過再跑一次" % (_owner(), STATE_ZH.get(t["state"], t["state"])))
                    if a.state is not None:
                        if t.get("state") == "hold":
                            a.state = console_asks.resume(t, a.state)
                        if a.state != "waiting_zhi":
                            console_asks.guard(t, "改成" + STATE_ZH.get(a.state, a.state))
                    if (a.title is not None and a.title.strip()) or results:   # 等他打勾時，他看到的東西不能變
                        console_asks.guard(t, "改標題或結果（只能寫進度 --note；要改就等他回，他可以退回）")
                stuck = console_asks.waiting_step(t) is not None
            if a.title is not None and a.title.strip():
                t["title"] = " ".join(a.title.split())
            if a.after and not after_known(data, tasks, a.after):
                sys.exit("找不到前一件：%s（要在同一個專案；tasks.json 與歸檔都沒有）" % a.after)
            for k, v in (("eta", a.eta), ("state", a.state), ("owner", a.owner), ("kind", a.kind), ("pane", a.pane), ("after", a.after)):
                if v is not None:
                    t[k] = v
            if a.note is not None:
                add_note(t, a.note, now)
                if not a.note.strip():
                    t["note"] = ""
            if start:
                t["start_at"] = start
            if results:
                try:
                    add_results(t, results)
                except TaskError as e:
                    sys.exit(str(e))
            if a.owner is not None and is_owner(a.owner) and a.state is None:
                t["state"] = "waiting_zhi"
            elif t.get("state") == "replied" and a.state is None and not stuck:  # 這格接手了：回到進行中（停在等打勾的不算，要再送卡）
                t["state"] = "doing"
            if stuck:
                console_asks.after_update(data, t)
            if was_new:   # 01-02：對「還沒人接」的那一筆下 update 就是接手
                import console_asks
                console_asks.claim(a.project, t, now)
            if t.get("state") == "scheduled" and not (t.get("start_at") or t.get("after")):
                sys.exit("排定要配 --start 時間或 --after 前一件的 id")
            if due_v is not None:
                set_due(t, due_v)
            mark_waiting(t, now)
            t["updated_at"] = now
            out = "%s：%s" % (t["id"], STATE_ZH.get(t["state"], t["state"]))
        elif a.cmd in ("split", "hold", "steps", "step", "back"):
            import console_asks
            t = find(tasks, a.id)
            with _Say():
                later = []
                console_asks.ensure(t, now)
                if t.get("steps") and console_asks.settle(a.project, data, [t], now, later):
                    L.write_json(path, tasks)
                    console_asks.flush(later)
                    sys.exit("%s 剛在卡上回了，或步驟剛停到等打勾，已經套上（現在：%s）。看過再跑一次" % (_owner(), STATE_ZH.get(t["state"], t["state"])))
                if a.cmd == "split":
                    out = "拆成 %d 件：%s" % (len(a.part), "、".join(console_asks.split(a.project, data, tasks, t, a.part, now)))
                elif a.cmd == "hold":
                    console_asks.hold(data, tasks, t, a.quote, now)
                    out = "%s：停著" % t["id"]
                elif a.cmd == "back":
                    out = "%s：%s" % (t["id"], console_asks.back(data, t, a.why, now))
                elif a.cmd == "step":
                    out = "%s：%s" % (t["id"], console_asks.step(data, t, a.note, now, results))
                else:
                    if a.step:
                        console_asks.set_steps(a.project, data, t, a.step, now)
                    zh = {"ok": "好了", "doing": "正在做", "wait": "等本人打勾", "todo": "還沒到"}
                    out = "\n".join(["%s：%d 步" % (t["id"], len(t.get("steps") or []))] + [
                        "  %d. %s%s（%s）" % (k, "本人:" if s.get("boss") else "", s.get("name"), zh.get(s.get("state"), s.get("state"))) for k, s in enumerate(t.get("steps") or [], 1)])
        elif a.cmd == "skip":
            import console_asks
            t = find(tasks, a.id)
            with _Say():
                console_asks.guard_skip(t)
                console_asks.skip(t, a.why, os.environ.get("HERDR_PANE_ID", ""), now)
            archive_append(data, t)
            out = "%s：已標這句不用做" % t["id"]
        elif a.cmd == "verify":
            # 重測退回二（總監 12-07）：指令列這一端的格子身分只有 HERDR_PANE_ID 環境變數，同一個使用者底下任何程式都能自己設成別的格號，
            # --by 也是自己填的；判斷不了是不是總監，所以指令列不能確認（不做成看起來有擋）。確認請本人在網頁登入後按。
            # 總監 12-07 定：指令列只記「回報已驗」（灰色空心勾＋「某某回報已驗，未經本人確認」），綠勾只收本人網頁登入按的確認
            me = os.environ.get("HERDR_PANE_ID", "")
            # 12-07 總監：--by 與 HERDR_PANE_ID 都是自己填的、沒驗證，一律標自稱
            by, claimed = (a.by.strip() if a.by and a.by.strip() else (me if PANE_RE.match(me or "") else "本機")), True
            t = find(tasks, a.id) if any(isinstance(x, dict) and x.get("id") == a.id for x in tasks) else None
            arch = t is None
            if arch:   # 已經從 tasks.json 拿掉的：在歸檔裡找，記好後追加一行
                t = next((x for x in archive_read(data) if x.get("id") == a.id), None)
                if t is None:
                    sys.exit("找不到任務 %s" % a.id)
            try:
                report(t, by, claimed, now, a.note, a.evidence)
            except TaskError as e:
                sys.exit(str(e))
            if (arch or t.get("archived_at")) and not archive_append(data, t):
                sys.exit("歸檔寫不進去，沒有記成（tasks.json 沒動）")
            out = "%s：已記「%s%s 回報已驗」——這不是確認，綠勾要本人在網頁登入後按確認%s" % (
                t["id"], by, "（自稱）" if claimed else "", "（回報的就是標完成的那一格）" if t["reported"]["same"] else "")
            if arch:
                print(out)
                return
        elif any(isinstance(x, dict) and x.get("id") == a.id and x.get("ask") and x.get("state") != "done" for x in tasks):
            import console_asks   # 01-02 規矩丁：本人的話列進來的，done 是交回，他打勾才結案
            t = find(tasks, a.id)
            with _Say():
                later = []
                console_asks.ensure(t, now)
                if t.get("steps") and console_asks.settle(a.project, data, [t], now, later):
                    L.write_json(path, tasks)
                    console_asks.flush(later)
                    sys.exit("%s 剛在卡上回了，或步驟剛停到等打勾，已經套上（現在：%s）。看過再跑一次" % (_owner(), STATE_ZH.get(t["state"], t["state"])))
                out = "%s：%s" % (t["id"], console_asks.hand_in(a.project, data, t, a.note, results, now))
            if a.kind:
                t["kind"] = a.kind
        else:
            t = find(tasks, a.id)
            if t.get("state") == "done":
                sys.exit("這筆已經結案")
            if t.get("steps"):   # 01-02：還有要本人打勾的步驟沒過，不能結案
                import console_asks
                with _Say():
                    console_asks.guard_done(t)
            t["state"], t["closed_at"], t["updated_at"] = "done", now, now
            if a.note is not None:
                add_note(t, a.note, now)
            if a.kind:
                t["kind"] = a.kind
            if results:
                try:
                    add_results(t, results)
                except TaskError as e:
                    sys.exit(str(e))
            me = os.environ.get("HERDR_PANE_ID", "")
            t["done_by"] = me if PANE_RE.match(me or "") else "本機"   # 指令列＝做的那一格自己標（灰勾）；驗收另外用 verify
            # 52842c0 重測退回（總監 12-07）：格號來自環境變數、誰都能設（也能設成本人的名字），done_by 只是自稱，畫面標「自稱」
            t["done_by_claimed"] = True
            gone = close_linked_open(data, t["id"], now)   # 12-08：結案時連到這件、還沒回的卡自動撤回
            if gone:
                add_note(t, "結案時自動撤回還沒回的卡：%s" % "、".join(gone), now)
                _sys_line(data, "〔交辦〕「%s」（工作 %s）結案，還沒回的卡 %s 已自動撤回。" % (t.get("title", ""), t["id"], "、".join(gone)), t["id"], "done_close", now)
            archived = archive_append(data, t)
            out = "%s：已結案%s%s" % (t["id"], "" if archived else "（歸檔寫不進去，先留在 tasks.json，之後會再試）",
                                    "；自動撤回還沒回的卡 %s" % "、".join(gone) if gone else "")
        promote(tasks, now, after_done_ids(data, tasks))
        sweep(data, tasks)
        L.write_json(path, tasks)
        if a.cmd == "done" and t.get("dev_todo") and t.get("state") == "done":
            record_done(a.project, t)
    print(out)


if __name__ == "__main__":
    main()
