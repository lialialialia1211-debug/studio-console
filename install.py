# 中控台安裝程式（C8 12-04）。用法：在中控台資料夾打 python install.py（中文別名 安裝.py 做的事一樣）
# 現在做到：檢查這台電腦要有的東西，用白話一行一行說結果；缺必要的就說去哪裡裝並停下。
# 產生 console_config.json：照程式格二的 console_config.example.json（欄位與格式都照它），加 --write-config 才真的寫。
# 加 --write-config 時接著建網站資料夾：中控台頁面、projects.json、每個專案的 控制台\data 骨架（只補缺的，不覆蓋）。
#   --project 名稱 可給好幾次，沒給就建一個空的「示範專案」；--port 換網站埠。之後用 python start.py 啟動。
# 12-05 C8（總監）：公開包預設用橋樑當格子後端。--write-config 時另外建橋樑的資料資料夾、虛擬環境 .venv，
#   並只裝 console\bridge\requirements.txt 釘死版本與雜湊的套件（本人 12-04 同意的 pywinpty、pyte 與相依 wcwidth）。
#   全部放在這個資料夾裡（資料預設在 .\資料\，--data 可改）；不寫系統資料夾與登錄檔、不用系統管理員、可以重跑（已有的不覆蓋）。
# 12-10 OSS-2（程式格二派）：--backend jobs＝工作頁模式（pane_backend.kind=jobs），不建 .venv、不裝 pywinpty／pyte，不靠 Herdr 與橋樑；
#   沒給時照舊是 bridge。
# 12-09（架構格）：加 --herdr 時設定檔寫 pane_backend.kind=herdr，不建橋樑的 .venv、不裝套件（給已經在用 Herdr 的電腦；見 console\herdr_addon）。
# 規矩：只讀狀態不讀內容——登入狀態只看「有沒有登入」，不印帳號、信箱；金鑰只看檔案在不在，不讀值。
import json, os, shutil, subprocess, sys
try:   # 12-10 雙語：黑底視窗跟網頁同一份字典；中文時什麼都不做
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import oss_i18n
    print = oss_i18n.wrap(print)  # noqa: A001
    T = oss_i18n.tr
except ImportError:
    T = str

MIN_PY = (3, 10)
MIN_CLAUDE = (2, 1, 336)  # 測過的 Claude Code 版本
HERE = os.path.dirname(os.path.abspath(__file__))
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def say(label, result, kind="ok"):
    """印一行：「檢查 xxx ........ 結果」。kind：ok 有、opt 選用沒有、bad 必要但沒有。"""
    mark = T({"ok": "", "opt": "（選用）", "bad": "  ← 要先處理"}[kind])
    label, result = T(label), T(result)
    if mark[:1] == "(":   # 英文的「(optional)」前面空一格；中文是全形括號，不受影響
        mark = " " + mark
    print("%s %s %s%s" % (label, "." * max(3, 34 - _width(label)), result, mark), flush=True)


def _width(s):
    return sum(2 if ord(c) > 0x2E80 else 1 for c in s)


def run(cmd, timeout=30):
    """跑一個指令，回 (結束碼, 輸出文字)；跑不起來回 (None, "")。子行程不帶 Herdr 的格子身分。"""
    env = {k: v for k, v in os.environ.items() if not k.startswith("HERDR_")}
    env["HERDR_RESTORE_SKIP"] = "1"
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=timeout, env=env, creationflags=NO_WINDOW)
        return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")
    except (OSError, subprocess.SubprocessError):
        return None, ""


def find_exe(name, guesses=()):
    p = shutil.which(name)
    if p:
        return p
    for g in guesses:
        g = os.path.expanduser(g)
        if os.path.isfile(g):
            return g
    return None


def ver_tuple(text):
    import re
    m = re.search(r"(\d+)\.(\d+)\.(\d+)", text or "")
    return tuple(int(x) for x in m.groups()) if m else None


# ---------------- 各項檢查：回 True 表示必要的都有 ----------------

def check_os():
    if os.name == "nt":
        say("檢查 作業系統", "Windows")
        return True
    say("檢查 作業系統", "不是 Windows：第一版只驗證過 Windows，可以試，但遇到問題請照實回報", "opt")
    return True


def check_python():
    v = sys.version_info
    if v[:2] >= MIN_PY:
        say("檢查 Python", "有（%d.%d.%d）" % v[:3])
        return True
    say("檢查 Python", "版本 %d.%d 太舊，要 %d.%d 以上：到 python.org 下載安裝，安裝時勾「Add python.exe to PATH」" % (v[0], v[1], MIN_PY[0], MIN_PY[1]), "bad")
    return False


def check_claude():
    exe = find_exe("claude", [r"~\.local\bin\claude.exe", "~/.local/bin/claude"])
    if not exe:
        # 12-05 C8：不擋安裝。第一次設定精靈會逐項列出服務，讓操作者確認、補裝後再接
        say("檢查 Claude Code", "找不到：照官方說明安裝 Claude Code，裝好後在終端機打 claude 登入一次（安裝照樣繼續，精靈會再提醒）", "opt")
        return True
    code, out = run([exe, "--version"])
    v = ver_tuple(out)
    vtxt = ".".join(map(str, v)) if v else "版本不明"
    code, out = run([exe, "auth", "status"])
    try:
        st = json.loads(out[out.index("{"):out.rindex("}") + 1])
    except ValueError:
        st = {}
    if not st.get("loggedIn"):
        say("檢查 Claude Code", "有（%s），但還沒登入：在終端機打 claude，照畫面登入自己的帳號（安裝照樣繼續，精靈會再提醒）" % vtxt, "opt")
        return True
    how = "訂閱帳號" if st.get("authMethod") == "claude.ai" else "API 金鑰" if st.get("apiKeySource") or st.get("authMethod") == "api_key" else "已登入"
    note = "" if v and v >= MIN_CLAUDE else "；這個版本沒測過（測過 %s 以上），可以先用" % ".".join(map(str, MIN_CLAUDE))
    say("檢查 Claude Code", "有（%s），已登入（%s）%s" % (vtxt, how, note))
    return True


def check_codex():
    exe = find_exe("codex")
    if not exe:
        say("檢查 Codex", "沒有（之後可以補；第一版先不接）", "opt")
        return
    code, out = run([exe, "login", "status"])
    logged = code == 0 and "logged in" in out.lower() and "not logged in" not in out.lower()
    say("檢查 Codex", "有，已登入" if logged else "有，還沒登入：要用時打 codex login", "ok" if logged else "opt")


def check_github():
    exe = find_exe("gh")
    if not exe:
        say("檢查 GitHub", "沒有 GitHub CLI（要連 GitHub 才需要：到 cli.github.com 安裝）", "opt")
        return False
    code, _ = run([exe, "auth", "status"])
    say("檢查 GitHub", "有，已登入" if code == 0 else "有 GitHub CLI，還沒登入：打 gh auth login", "ok" if code == 0 else "opt")
    return code == 0


def check_linear(secrets_dir, key_file):
    """只看金鑰檔在不在、是不是空的；不讀內容。"""
    p = os.path.join(secrets_dir, key_file) if secrets_dir and key_file else None
    if p and os.path.isfile(p) and os.path.getsize(p) > 0:
        say("檢查 Linear", "已連上（金鑰檔在 %s）" % secrets_dir)
        return True
    say("檢查 Linear", "還沒連上：在 Linear 建一把自己的個人金鑰，存成 %s" % (p or "secrets 資料夾裡的 linear.key"), "opt")
    return False


# ---------------- 中控台本體在哪、設定檔 ----------------

def find_console():
    """找中控台程式：本檔在整包的根目錄時是 .\\console；本檔放在 console\\jobs\\ 時是上一層。找不到回 None。"""
    for d in (os.environ.get("JOBS_CONSOLE_DIR"), os.path.join(HERE, "console"), os.path.dirname(HERE)):
        if d and os.path.isfile(os.path.join(d, "console_config.example.json")) and os.path.isfile(os.path.join(d, "console_lib.py")):
            return d
    return None


def config_path(console_dir):
    return os.environ.get("CONSOLE_CONFIG") or os.path.join(console_dir, "console_config.json")


def build_config(console_dir, answers, github_ok, linear_ok):
    """照 console_config.example.json 產生設定內容（保留它的欄位、順序與 _說明），只換掉值。
    這台電腦的值（本人的名字、工作室資料夾、對外網址、顯卡、三個帳號）一律不帶到別台。"""
    with open(os.path.join(console_dir, "console_config.example.json"), encoding="utf-8-sig") as f:
        cfg = json.load(f)
    cfg["owner"]["name"] = answers["owner"]
    cfg["owner"]["email"] = answers.get("email") or ""
    p = cfg["paths"]
    p["studio_root"] = answers["studio_root"]
    p["site_root"] = answers["site_root"]
    p["tools_root"] = os.path.dirname(console_dir)
    p["python_exe"] = sys.executable
    # 其餘路徑（secrets_dir、projects_dir…）保留範本寫法，例如 {tools_root}\\secrets，由 console_config.py 展開
    cfg["web"]["public_url"] = ""  # 第一次裝只在本機用；要接對外網址另外設定（C4）
    cfg["web"]["art_host"] = ""
    if answers.get("port"):
        cfg["web"]["port"] = answers["port"]  # 8001 被別的程式占用時用 --port 換
    acct = os.environ.get("CLAUDE_CONFIG_DIR") or "~\\.claude"
    cfg["ai"]["accounts"] = [{"name": answers["owner"], "config_dir": acct}]
    cfg["ai"]["default_account"] = answers["owner"]
    cfg["gpus"]["list"] = []
    cfg["integrations"]["github"]["enabled"] = bool(github_ok)
    cfg["integrations"]["linear"]["enabled"] = bool(linear_ok)
    pb = cfg.setdefault("pane_backend", {})
    if answers.get("backend") == "jobs":  # 12-10 OSS-2：工作頁模式，不填任何橋樑欄位
        pb["kind"] = "jobs"
        pb["bridge_url"] = ""
        pb["bridge_key_file"] = ""
        pb.setdefault("watch_roles", {})
        return cfg
    pb["kind"] = "herdr" if answers.get("herdr") else "bridge"  # 12-05 總監：公開包預設橋樑；12-09 --herdr＝這台已經在用 Herdr，格子照 Herdr 開（不建 .venv、不裝橋樑套件）
    pb["bridge_url"] = "http://127.0.0.1:%d" % answers["bridge_port"]
    pb["bridge_home"] = answers["bridge_home"]
    pb["bridge_key_file"] = os.path.join(answers["bridge_home"], "state", "view.key")
    pb["bridge_dir"] = os.path.join(HERE, "console", "bridge")  # 橋樑程式所在（精靈用來找程式）
    pb["bridge_python"] = venv_python()  # 橋樑用的 Python：整包資料夾裡的 .venv（精靈用來檢查套件）
    pb.setdefault("watch_roles", {})
    return cfg


def answers_from_args(argv):
    """第一次設定頁做好之前，先用參數給：--owner 名字 --studio-root 路徑 --site-root 路徑 [--email 信箱]。
    沒給的用預設：名字＝這台的使用者名稱；資料都放在本資料夾的「資料」底下（12-05：整包裝在一個資料夾裡；--data 可改）。"""
    def arg(name):
        return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else None
    base = os.path.abspath(arg("--data") or os.path.join(HERE, "資料"))
    return {"owner": arg("--owner") or os.environ.get("USERNAME") or os.environ.get("USER") or "我",
            "email": arg("--email") or "",
            "studio_root": arg("--studio-root") or os.path.join(base, "工作室"),
            "site_root": arg("--site-root") or os.path.join(base, "網站"),
            "port": int(arg("--port")) if (arg("--port") or "").isdigit() else None,
            "backend": arg("--backend") or default_backend(),
            "bridge_home": os.path.join(base, "橋樑"),
            "bridge_port": int(arg("--bridge-port")) if (arg("--bridge-port") or "").isdigit() else 8890,
            "herdr": "--herdr" in argv}


def default_backend():
    """沒給 --backend：有橋樑程式（console\\bridge）就照舊用 bridge；最小版包沒有這個資料夾，自動當 jobs（12-10 OSS-2）。"""
    has = any(os.path.isfile(os.path.join(d, "bridge.py")) for d in (os.path.join(HERE, "console", "bridge"), os.path.join(HERE, "bridge")))
    return "bridge" if has else "jobs"


class ConfigBusy(OSError):
    """寫設定的子行程回報等不到設定檔的鎖（console_config.ConfigBusy）；最外層印一句白話後結束。"""


def write_config(console_dir, path, cfg):
    """寫成新檔（已有的不覆蓋，呼叫前先查）。用程式格二 console_config.py 的 write()（12-04 加的，先寫暫存再換名）；
    舊版沒有 write() 時才自己照同樣方式寫。另開行程，理由同 verify_config。"""
    code = ("import sys,json;sys.dont_write_bytecode=True;sys.path.insert(0,sys.argv[1]);import console_config as cc;"
            "cfg=json.loads(sys.stdin.buffer.read().decode('utf-8'))\n"
            "try:\n print('cc' if hasattr(cc,'write') and not cc.write(cfg,sys.argv[2]) is None else 'none')\n"
            "except OSError as e:\n"
            " if not any(c.__name__=='ConfigBusy' for c in type(e).__mro__): raise\n"
            " print('busy')")
    r = subprocess.run([sys.executable, "-c", code, console_dir, path], input=json.dumps(cfg, ensure_ascii=False).encode("utf-8"),
                       capture_output=True, creationflags=NO_WINDOW)
    if r.stdout.strip() == b"cc":
        return "console_config.write"
    if r.stdout.strip() == b"busy":
        raise ConfigBusy("設定檔正被別的程式使用")
    if r.returncode != 0:
        raise OSError((r.stderr or r.stdout).decode("utf-8", "replace")[-300:])
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)
    return "自己寫"


def verify_config(console_dir, path):
    """用程式格二的 console_config.py 讀回剛寫的檔，確認它讀得懂。另開行程，免得它的快取影響本程式。"""
    code = ("import sys,json;sys.dont_write_bytecode=True;sys.path.insert(0,sys.argv[1]);import console_config as cc;"
            "print(json.dumps({'present':cc.present(),'owner':cc.get('owner.name'),'studio_root':cc.path('studio_root',None),"
            "'secrets_dir':cc.path('secrets_dir',None),'backend':cc.pane_backend(),'site_root':cc.path('site_root',None),"
            "'director':cc.director(),'port':cc.get('web.port',8001)},ensure_ascii=False))")
    env = dict(os.environ, CONSOLE_CONFIG=path, PYTHONIOENCODING="utf-8")
    r = subprocess.run([sys.executable, "-c", code, console_dir], capture_output=True, env=env, creationflags=NO_WINDOW)
    try:
        return json.loads(r.stdout.decode("utf-8"))
    except ValueError:
        return {"error": (r.stderr or r.stdout).decode("utf-8", "replace")[:300]}


# ---------------- 網站資料夾與首頁 ----------------
# 照 console_init.py 的骨架（只讀過它，不呼叫它：它在開發用的電腦上會動到真資料），只建缺的、不覆蓋任何已有的檔。
# 第一格 12-04 確認：頁面就是公開包的 console\index.html 複製到 <site_root>\控制台\index.html；
# projects.json 每一筆（含 home:true 那筆）的 <site_root>\<path>\控制台\data\ 要存在，伺服器才認這個專案。
CONSOLE_DIR = "控制台"
COLORS = ["#5b9bf0", "#e68aa8", "#5fbf8a", "#b48ef0", "#e0905f"]
BAD_NAME = set('<>:"/\\|?*')


def _dev_studio_root():
    """開發機的工作室資料夾：console\\dev_defaults.json 的 studio_root（只在開發機，不進公開包；12-09 不外流）。別台回空字串。"""
    try:
        with open(os.path.join(HERE, "console", "dev_defaults.json"), encoding="utf-8-sig") as f:
            v = json.load(f).get("studio_root")
        return v if isinstance(v, str) else ""
    except (OSError, ValueError, AttributeError):
        return ""


def forbidden_roots():
    """開發用的電腦上真資料所在的位置：網站根目錄絕不能落在這些底下（總監 12-04 硬限制）。"""
    roots = [os.path.join(os.path.expanduser("~"), "Downloads", "遠端下載"), _dev_studio_root()]
    return [r for r in roots if r and os.path.isdir(r)]  # 只在真的有這些資料夾的電腦（開發機）上擋；別台沒有就不影響


def _inside(path, root):
    a, b = os.path.normcase(os.path.realpath(path)), os.path.normcase(os.path.realpath(root))
    try:
        return os.path.commonpath([a, b]) == b
    except ValueError:  # 不同磁碟
        return False


def demo_sets():
    """包裡附的示範資料：console\\demo\\<專案名>\\*.md（虛構內容）。回 {專案名: 資料夾}。"""
    d = os.path.join(HERE, "console", "demo")
    if not os.path.isdir(d):
        return {}
    return {n: os.path.join(d, n) for n in sorted(os.listdir(d)) if os.path.isdir(os.path.join(d, n))}


def project_names(argv):
    """--project 名稱（可以給好幾次）；沒給就用包裡附的示範專案，再沒有就建一個空的「示範專案」。"""
    names = [argv[i + 1] for i, a in enumerate(argv[:-1]) if a == "--project"]
    return names or list(demo_sets()) or ["示範專案"]


def welcome_line():
    """新專案對話裡的第一則歡迎訊息，格式照 console_lib.lead_line（console_init.py 也放這一則）。
    對話檔是空的時候頁面讀它會拿到 416，放一則就沒有這個問題。"""
    import datetime, time
    now = datetime.datetime.now()
    rec = {"id": "l%s_%03d" % (now.strftime("%Y%m%d_%H%M%S"), int(time.time() * 1000) % 1000),
           "at": now.astimezone().isoformat(timespec="seconds"), "from": "lead", "who": "主企劃", "kind": "chat",
           "text": "這裡是專案控制台。左邊直接打字跟我說話；右邊是我要你看的圖、文件和要你決定的事，在右邊按的每一下我都收得到，不用另外通知。"}
    return json.dumps(rec, ensure_ascii=False) + "\n"


def site_plan(console_dir, site_root, director, names):
    """回 (要建的資料夾與檔案 [(路徑, 內容或 None=資料夾或複製)], 錯誤)。"""
    if not site_root or not os.path.isabs(site_root):
        return None, "網站資料夾不是完整路徑：%s" % site_root
    for bad in forbidden_roots():
        if _inside(site_root, bad):
            return None, "網站資料夾 %s 在 %s 底下，為了不動到開發用電腦的真資料，安裝程式不在這裡建任何東西" % (site_root, bad)
    for n in names:
        if not n.strip() or set(n) & BAD_NAME or n.startswith((".", "_")) or n == CONSOLE_DIR or len(n) > 40:
            return None, "專案名稱不能用：%s（不能有 < > : \" / \\ | ? *，不能用點或底線開頭，也不能叫「控制台」）" % n
    shared = os.path.join(site_root, CONSOLE_DIR)
    entries = [{"name": director, "path": director, "color": "#e3ad55", "home": True}]
    entries += [{"name": n, "path": n, "color": COLORS[i % len(COLORS)]} for i, n in enumerate(names) if n != director]
    plan = [(os.path.join(shared, "index.html"), ("copy", os.path.join(console_dir, "index.html"))),
            (os.path.join(shared, "projects.json"), json.dumps(entries, ensure_ascii=False, indent=1) + "\n"),
            (os.path.join(shared, "project_labels.json"), "{}\n")]   # 專案代號對照表（空的）：頁面讀到就不出 404 紅字
    demos = demo_sets()
    for e in entries:
        data = os.path.join(site_root, e["path"], CONSOLE_DIR, "data")
        plan.append((os.path.join(data, "items"), None))
        # 12-06 C4 驗收 G4/G5：milestones.json（空清單＝頁面收起里程碑列）、總監那筆的 recall.json（空＝沒有監看資料），頁面讀到就不出 404 紅字
        # G7：示範專案的 md 也放進網站的 <專案>\文件\，登記到 docs.json，規格書分頁才看得到
        docs = []
        if e["path"] in demos:
            for fn in sorted(os.listdir(demos[e["path"]])):
                src = os.path.join(demos[e["path"]], fn)
                if os.path.isfile(src) and fn.endswith(".md"):
                    plan.append((os.path.join(site_root, e["path"], "文件", fn), ("copy", src)))
                    docs.append({"title": fn[:-3], "url": "/%s/文件/%s" % (e["path"], fn), "note": "示範資料（虛構）"})  # 網址不先編碼：頁面 urlOf() 自己編（先編會變兩次、404）
        files = [("chat.jsonl", welcome_line()), ("feed.jsonl", ""), ("alive.json", "{}\n"),
                 ("docs.json", json.dumps(docs, ensure_ascii=False, indent=1) + "\n"), ("assets.json", "[]\n"), ("tasks.json", "[]\n"),
                 ("milestones.json", '{"milestones": []}\n')]
        if e.get("home"):
            files.append(("recall.json", "{}\n"))
        for name, body in files:
            plan.append((os.path.join(data, name), body))
    # 示範專案的工作檔：複製到 <資料>\示範資料\<專案名>\，精靈可以把它加成專案資料夾
    for n in names:
        if n in demos:
            for fn in sorted(os.listdir(demos[n])):
                src = os.path.join(demos[n], fn)
                if os.path.isfile(src):
                    plan.append((os.path.join(os.path.dirname(site_root), "示範資料", n, fn), ("copy", src)))
            tpl = os.path.join(demos[n], "數值設定.json")  # 示範數值表（虛構）：數值分頁有一張表可看，source_root 換成這台的示範資料夾
            if os.path.isfile(tpl):
                with open(tpl, encoding="utf-8") as f:
                    conf = json.load(f)
                conf["source_root"] = os.path.join(os.path.dirname(site_root), "示範資料", n)
                plan.append((os.path.join(site_root, n, CONSOLE_DIR, "data", "mods", "numbers", "設定.json"), json.dumps(conf, ensure_ascii=False, indent=1) + "\n"))
    return plan, None


def merge_projects(path, body):
    """12-06 C4 驗收 G2：把 --project 給的新專案加進 projects.json 後面（原本的一筆都不動；檔案不在就新建）。回加了幾筆。
    12-06 總監：寫 projects.json 一律走中控台的同一個入口（console_config.update_json：跨行程鎖、讀改寫、暫存檔名帶亂數、
    換檔重試）；舊版中控台沒有這個入口時才照舊自己寫。讀不懂就不動它。"""
    new = json.loads(body)
    st = {"n": 0}

    def fn(cur):
        have = {p.get("path") for p in cur if isinstance(p, dict)}
        add = [dict(e) for e in new if e["path"] not in have]
        for i, e in enumerate(add):
            e["color"] = COLORS[(len(cur) + i) % len(COLORS)]
        st["n"] = len(add)
        return cur + add if add else None

    try:
        import console_config as cc
        upd = getattr(cc, "update_json", None)
    except ImportError:
        upd = None
    if upd:
        try:
            upd(path, fn, empty=list)
        except ValueError:
            return 0
        return st["n"]
    try:
        with open(path, encoding="utf-8-sig") as f:
            cur = json.load(f)
    except FileNotFoundError:
        cur = []
    except (OSError, ValueError):
        return 0
    if not isinstance(cur, list):
        return 0
    out = fn(cur)
    if out is not None:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
        os.replace(tmp, path)
    return st["n"]


def build_site(plan):
    """照計畫建；已經存在的一律跳過（projects.json 例外：新專案合併進去）。回 (新建幾個, 跳過幾個)。"""
    made = skipped = 0
    for path, body in plan:
        if os.path.basename(path) == "projects.json" and isinstance(body, str):   # 不管在不在都走同一個入口（12-06）
            os.makedirs(os.path.dirname(path), exist_ok=True)
            if merge_projects(path, body):
                made += 1
            else:
                skipped += 1
            continue
        if os.path.exists(path):
            skipped += 1
            continue
        if body is None:
            os.makedirs(path)
        else:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            tmp = path + ".tmp"
            if isinstance(body, tuple):  # ("copy", 來源)
                shutil.copyfile(body[1], tmp)
            else:
                with open(tmp, "w", encoding="utf-8", newline="\n") as f:
                    f.write(body)
            os.replace(tmp, path)
        made += 1
    return made, skipped


def secrets_location(console_dir):
    """金鑰資料夾與 Linear 金鑰檔名：照 console_config 的 paths.secrets_dir 與 integrations.linear.key_file。
    沒有設定檔時 console_config.path() 會原樣回預設值，所以這裡自己補 <tools_root>\\secrets（程式格二 12-04 提醒）。"""
    if not console_dir:
        return None, "linear.key"
    default = os.path.join(os.path.dirname(console_dir), "secrets")
    sys.dont_write_bytecode = True  # 讀中控台的程式時不在它的資料夾留下快取檔
    sys.path.insert(0, console_dir)
    try:
        import console_config as cc
        return cc.path("secrets_dir", default) or default, cc.get("integrations.linear.key_file", "linear.key")
    except Exception:  # 設定檔讀不懂時照預設，不擋安裝
        return default, "linear.key"


# ---------------- 橋樑：資料資料夾與虛擬環境（12-05 C8） ----------------

def venv_python():
    return os.path.join(HERE, ".venv", "Scripts" if os.name == "nt" else "bin", "python.exe" if os.name == "nt" else "python")


def setup_bridge(console_dir, bridge_home):
    """建橋樑的資料資料夾（設定檔、空的角色表；已有的不覆蓋）與 .venv，裝釘死雜湊的套件。回 True＝可以用。"""
    bdir = os.path.join(console_dir, "bridge")
    req = os.path.join(bdir, "requirements.txt")
    if not os.path.isfile(os.path.join(bdir, "bridge.py")) or not os.path.isfile(req):
        print("  這一包沒有橋樑（console\\bridge），跳過")
        return False
    os.makedirs(os.path.join(bridge_home, "state"), exist_ok=True)
    sf = os.path.join(bridge_home, "bridge_settings.json")
    if not os.path.isfile(sf):
        with open(os.path.join(bdir, "bridge_settings.example.json"), encoding="utf-8") as f:
            s = {k: v for k, v in json.load(f).items() if not k.startswith("_")}  # 範本裡的說明欄位不帶進去
        with open(sf, "w", encoding="utf-8") as f:
            json.dump(s, f, ensure_ascii=False, indent=1)
        print("  橋樑設定檔：新建 %s" % sf)
    rf = os.path.join(bridge_home, "roles.json")
    if not os.path.isfile(rf):  # 空的角色表：誰當哪一格、權限多大，由第一次設定精靈寫
        with open(rf, "w", encoding="utf-8") as f:
            json.dump({"roles": {}, "schedules": []}, f, ensure_ascii=False, indent=1)
        print("  角色表：新建空的 %s（第一次設定時指派）" % rf)
    py = venv_python()
    if not os.path.isfile(py):
        print("  建虛擬環境 .venv（只在這個資料夾裡）…", flush=True)
        r = subprocess.run([sys.executable, "-m", "venv", os.path.join(HERE, ".venv")], capture_output=True, creationflags=NO_WINDOW)
        if r.returncode != 0:
            print("  建不起虛擬環境：%s" % (r.stderr or r.stdout).decode("utf-8", "replace")[-300:])
            return False
    code, _ = run([py, "-c", "import winpty, pyte"])
    if code == 0:
        print("  橋樑要的套件已經裝好")
        return True
    print("  安裝橋樑要的套件（pywinpty、pyte、wcwidth；版本與雜湊照 requirements.txt，只收官方編好的檔）…", flush=True)
    r = subprocess.run([py, "-m", "pip", "install", "--disable-pip-version-check", "--no-input", "--no-cache-dir", "--require-hashes",
                        "--only-binary", ":all:", "--no-deps", "-r", req], capture_output=True, creationflags=NO_WINDOW)
    if r.returncode != 0:
        print("  沒裝成（原文最後幾行）：\n%s" % (r.stdout + r.stderr).decode("utf-8", "replace")[-600:])
        print("  常見原因：沒有網路、Python 不是 64 位元、或這個 Python 版本還沒有官方編好的 pywinpty。")
        return False
    code, _ = run([py, "-c", "import winpty, pyte"])
    print("  " + ("已裝好" if code == 0 else "裝了但載入不了，請把上面的訊息回報"))
    return code == 0


def main():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except AttributeError:
            pass
    print("中控台安裝：先檢查這台電腦\n")
    ok = all([check_os(), check_python(), check_claude()])
    check_codex()
    gh = check_github()
    console_dir = find_console()
    sd, kf = secrets_location(console_dir)
    ln = check_linear(sd, kf)
    print()
    if not ok:
        print("有必要的東西還沒準備好（上面標「要先處理」的那幾行）。處理完再打一次 python install.py。")
        return 1
    if not console_dir:
        print("必要的都有了。這個資料夾只有工作底層（jobs），沒有整套中控台：")
        print("  可以先用 python -I jobs_standalone.py 開獨立的工作頁試跑；整套中控台放進來之後再跑一次本程式。")
        return 0
    path = config_path(console_dir)
    write = "--write-config" in sys.argv
    if "--backend" in sys.argv and answers_from_args(sys.argv)["backend"] not in ("jobs", "bridge"):
        print("--backend 只收 jobs 或 bridge。這次什麼都沒寫。")
        return 2
    if os.path.isfile(path):
        print("設定檔已經有了：%s（不會覆蓋；要重來請先把它移到別處）" % path)
    else:
        ans = answers_from_args(sys.argv)
        cfg = build_config(console_dir, ans, gh, ln)
        print("設定檔：%s" % path)
        print("  名字：%s；工作室資料夾：%s；網站資料夾：%s" % (ans["owner"], ans["studio_root"], ans["site_root"]))
        print("  GitHub：%s；Linear：%s；開工作：%s" % ("開" if gh else "關", "開" if ln else "關",
              "用本機的 Claude Code（不靠 Herdr；工作頁模式）" if ans.get("backend") == "jobs" else
              "照這台的 Herdr 開格子（--herdr；另照 console\\herdr_addon 的說明裝附加包）" if ans.get("herdr") else "用本機的 Claude Code（不靠 Herdr；橋樑）"))
        if not write:
            print("  （這是預覽；確認後加 --write-config 才會寫入。可用 --owner、--studio-root、--site-root、--email、--port 改上面的值）")
            site_root, director, names = ans["site_root"], "總監", project_names(sys.argv)
            plan, err = site_plan(console_dir, site_root, director, names)
            print("網站資料夾：%s" % site_root)
            print("  " + (err if err else "會建：中控台頁面、專案清單，與 %d 個專案的資料夾（%s）" % (1 + len(names), "、".join([director] + names))))
            return 0
        how = write_config(console_dir, path, cfg)
        v = verify_config(console_dir, path)
        if not v.get("present"):
            print("寫好了，但中控台讀不懂這個檔：%s" % v.get("error"))
            return 1
        print("  已寫入，中控台讀得懂（工作室資料夾 %s、金鑰資料夾 %s、開工作方式 %s；用 %s 寫入）" % (v["studio_root"], v["secrets_dir"], v["backend"], how))
    if not write:
        print("\n（沒有加 --write-config，網站資料夾沒有動。）")
        return 0
    # 網站資料夾：一律照設定檔現在的值（已有設定檔時也是），寫之前先印出根路徑並檢查不在真資料底下
    v = verify_config(console_dir, path)
    if not v.get("present") or not v.get("site_root"):
        print("讀不到設定檔裡的網站資料夾，沒有建任何東西：%s" % (v.get("error") or path))
        return 1
    site_root = os.environ.get("CONSOLE_ROOT") or v["site_root"]  # 跟網站伺服器同一個順序（console_lib.remote_root）
    print("\n網站資料夾（將寫入的根路徑）：%s" % site_root)
    plan, err = site_plan(console_dir, site_root, v.get("director") or "總監", project_names(sys.argv))
    if err:
        print("  中止：" + err)
        return 1
    made, skipped = build_site(plan)
    if v.get("studio_root") and not os.path.isdir(v["studio_root"]) and not any(_inside(v["studio_root"], b) for b in forbidden_roots()):
        os.makedirs(v["studio_root"])
    print("  新建 %d 個、已存在跳過 %d 個（已有的檔一律不覆蓋）" % (made, skipped))
    sys.path.insert(0, console_dir)
    import console_config as cc  # 已在上面確認讀得懂
    cc.CONFIG = path
    if cc.pane_backend() == "bridge":
        print("\n橋樑（AI 格子後端）：")
        if not setup_bridge(console_dir, cc.get("pane_backend.bridge_home") or os.path.join(os.path.dirname(site_root), "橋樑")):
            print("  橋樑沒有準備好；網站仍可啟動，但 AI 格子要等這一步處理完。")
            return 1
    print("\n下一步：start.py 會接著啟動中控台並打開第一次設定 http://127.0.0.1:%s/__setup/wizard（只跑了安裝就打 python start.py）；設定好以後平常用 http://127.0.0.1:%s/控制台/" % (v.get("port"), v.get("port")))
    return 0


BUSY_LINE = "設定檔或首頁專案清單正被別的程式使用（可能中控台正在存），請稍後再執行一次。這次沒有改。"


def is_busy(e):
    """console_config 等不到設定檔的寫入鎖時丟 ConfigBusy；照類別名字認（舊版中控台沒有這個類別也不會出錯）。"""
    return any(c.__name__ == "ConfigBusy" for c in type(e).__mro__)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # noqa: BLE001
        if not is_busy(e):
            raise
        print(BUSY_LINE)
        sys.exit(1)
