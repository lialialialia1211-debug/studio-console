"""監看只有這一份（12-24）：每個對話視窗的常駐監看和叫醒都跑 listen\\ 底下這兩支，要改只改這裡。

  python listen\\watch_keep.py <專案>     常駐：一直掛著那一頁的監看，收到的每一行寫進紀錄（用 Bash 的背景工作開）
  python listen\\watch_next.py <專案>     等紀錄出現新的一行，印出來就結束，叫醒那一格；處理完再開一次（一樣用背景工作開）
  python console_listen.py hint <格號>    這一格該掛哪一頁、要跑哪兩行（開新對話時由身分提醒程式自動帶進去）
  python console_listen.py list           哪一頁的紀錄放在哪

紀錄放哪：<studio_root>\\listen\\dirs.json 有寫的照它（12-24 以前就在用的資料夾，位置不動）；寫 null 是那一頁自己管，不提醒也不能用這支開；
沒寫的放 <studio_root>\\listen\\<專案>。這個資料夾不在網站底下，也不在上傳備份的範圍。
檔名 watch_keep.py、watch_next.py 不能改：console_unheard.py 靠檔名認有沒有人在聽。
"""
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import console_config as C  # noqa: E402
import console_lib as L  # noqa: E402

HOLD = 15 * 60      # 秒：例行的「沒有更新」提醒最多攢多久才一起叫醒
AGAIN = 10          # 秒：監看斷了多久後重掛
BUSY_AGAIN = 60     # 秒：已有另一份在跑時多久再試（它停了就接手）
SELF_MANAGED = object()


def base():
    return os.path.join(C.path("studio_root", C.dev_root()), "listen")


def _dirs():
    try:
        with open(os.path.join(base(), "dirs.json"), encoding="utf-8-sig") as f:
            d = json.load(f)
    except FileNotFoundError:
        return {}
    if not isinstance(d, dict):
        raise ValueError("listen\\dirs.json 要是一個物件")
    return d


def home(project):
    """這一頁的紀錄資料夾；自己管的回 SELF_MANAGED。dirs.json 讀不懂就丟錯，不要猜一個新位置（會漏話）。"""
    d = _dirs()
    if project in d:
        return SELF_MANAGED if d[project] is None else d[project]
    return os.path.join(base(), project.replace("/", "_"))


def _need(project):
    project = project.replace("\\", "/").strip("/")
    h = home(project)
    if h is SELF_MANAGED:
        raise SystemExit("%s 的監看由那一格自己管，這裡不開" % project)
    L.data_dir(project)      # 沒有這一頁就在這裡停下來說
    os.makedirs(h, exist_ok=True)
    return project, h


# ---------- 常駐 ----------

def keep(project, watch=os.path.join(HERE, "console_watch.py")):
    project, h = _need(project)
    log = os.path.join(h, "watch_stream.log")

    def put(s):
        with open(log, "a", encoding="utf-8") as f:
            f.write(s + "\n")
    told = False
    while True:
        p = subprocess.Popen([sys.executable, "-u", "-X", "utf8", watch, project, "--resume", "--single"],
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
        busy = False
        try:
            for line in p.stdout:
                line = line.rstrip("\n")
                if line.startswith("[監看已在跑]"):
                    busy = True
                elif line.strip():
                    put(line)
        finally:
            try:
                p.terminate()
            except OSError:
                pass
        p.wait()
        if not (busy and told):   # 已有一份在跑：只記一次，不要一直寫
            put("[監看重掛] %s %s" % (time.strftime("%H:%M:%S"), "已經有一份在跑，等它停了再接手" if busy else
                                  "console_watch 結束（代碼 %s），%d 秒後重掛" % (p.returncode, AGAIN)))
        told = busy
        time.sleep(BUSY_AGAIN if busy else AGAIN)


# ---------- 叫醒 ----------

def is_nag(line):
    return line.startswith("[系統提醒]") and "沒有更新" in line


def wait_next(project, tick=1.0, hold=HOLD):
    """印出新的行就回來。先印再記位置：印之前被停掉，下一次還會再印，不會漏。"""
    project, h = _need(project)
    log, posf = os.path.join(h, "watch_stream.log"), os.path.join(h, "watch_next.pos")
    try:
        with open(posf) as f:
            pos = int(f.read().strip())
    except (OSError, ValueError):
        pos = 0
    saved = pos          # 檔裡記著的位置；攢提醒時 pos 會先往前走，兩個不一樣（12-27）
    held, since = [], None
    while True:
        size = os.path.getsize(log) if os.path.exists(log) else 0
        pos = 0 if size < pos else pos
        real, end = [], pos
        if size > pos:
            with open(log, "rb") as f:
                f.seek(pos)
                data = f.read()
            cut = data.rfind(b"\n") + 1      # 只吃到最後一個換行，半行留到下次
            end = pos + cut
            for line in data[:cut].decode("utf-8", "replace").splitlines():
                if not line.strip() or line.startswith(("[監看重掛]", "[監看已在跑]", "監看中：")):
                    continue
                if is_nag(line):
                    held.append(line)
                    since = since or time.time()
                else:
                    real.append(line)
        done = real or (held and time.time() - since >= hold)
        if done:
            print("\n".join(held + real), flush=True)
        if end != saved and (done or not held):   # 攢著的提醒還沒印，位置先不記；印了就要記，不然下次重掛又送同一則
            with open(posf, "w") as f:
                f.write(str(end))
            saved = end
        pos = end
        if done:
            return
        time.sleep(tick)


# ---------- 新視窗要掛哪一頁 ----------

def _alive_pane(project):
    try:
        with open(os.path.join(L.remote_root(), *project.split("/"), L.CONSOLE_DIR, "data", "alive.json"), encoding="utf-8") as f:
            d = json.load(f)
        return (d.get("pane") or "", str(d.get("at") or "")) if isinstance(d, dict) else ("", "")
    except (OSError, ValueError):
        return "", ""


def for_pane(pane, roles):
    """格號 → 該掛的頁；不用掛的回 None。登記的第二窗最先，再來是上次在這一格監看的頁；
    都沒有（新開的專案）才看身分：這一格是那個專案的主窗，而且那一頁沒有還開著的格在顧。"""
    ps = [p for p in L.read_projects() if isinstance(p, dict) and isinstance(p.get("path"), str) and p.get("split") is not False
          and not p.get("archived")   # 12-30：收進封存的不叫人掛，掛了之後停掉又會去吵總監
          and not (p.get("parent") and "split" not in p)]   # 12-26：掛在別頁下面的子頁已經沒有按鈕進得去（第二批本人通過），不再叫人掛
    for p in ps:
        if p.get("split") and pane in (p.get("panes") or []):
            return p["path"]
    live = {p["path"]: _alive_pane(p["path"]) for p in ps}
    seen = sorted((at, path) for path, (who, at) in live.items() if who == pane)
    if seen:
        return seen[-1][1]
    me = roles.get(pane) or {}
    ident = str(me.get("identity") or "")
    for p in ps:
        if p.get("split") or p["path"] != me.get("project") or ident.startswith("（"):
            continue
        who = live[p["path"]][0]
        open_ = who and who in roles and not str(roles[who].get("identity") or "").startswith("（")
        words = ["主企劃", "主程式", "開發格", "協調"] + ([p["lead"]] if isinstance(p.get("lead"), str) and p["lead"] else [])
        if not open_ and re.search("|".join(map(re.escape, words)), ident):
            return p["path"]
    return None


def lines_for(project):
    exe = 'python -u -X utf8 "%s" "%s"'
    return [exe % (os.path.join(HERE, "listen", n), project) for n in ("watch_keep.py", "watch_next.py")]


def hint(pane, roles):
    project = for_pane(pane, roles)
    if not project or home(project) is SELF_MANAGED:
        return ""
    k, n = lines_for(project)
    return ("這一格要掛「%s」頁的監看，沒掛就收不到本人在中控台打的話。先看是不是已經掛著，沒有才掛；兩行都用 Bash 的背景工作（run_in_background）開：\n"
            "  常駐：%s\n  叫醒：%s\n叫醒那支收到話會印出來並結束，處理完再開一次。" % (project, k, n))


def main():
    L.utf8_stdout()
    a = sys.argv[1:]
    if a[:1] == ["hint"] and len(a) in (2, 3):
        roles = {}
        if len(a) == 3:
            with open(a[2], encoding="utf-8-sig") as f:
                roles = json.load(f)
        print(hint(a[1], roles))
        return 0
    if a == ["list"]:
        for p in L.read_projects():
            if isinstance(p, dict) and p.get("split") is not False and p.get("path"):
                h = home(p["path"])
                print("%s\t%s" % (p["path"], "自己管" if h is SELF_MANAGED else h))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
