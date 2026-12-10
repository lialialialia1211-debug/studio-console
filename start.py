# 中控台啟動程式（C8 12-04）。用法：python start.py              啟動並打開瀏覽器
#                                  python start.py --dry-run    只說會怎麼啟動，不真的啟動（--只看看 也可以）
# 中文別名 啟動.py 做的事一樣。
# 取代「開機時用 Herdr 的格子一次啟動全部服務」。設定照 console_config.json（C3 程式格二），沒有設定檔時用預設。
# 找得到整套中控台：啟動網站伺服器 files_web_server.py（之後由第一格把工作分頁掛進去）。
# 找不到（只有 jobs 這一包）：啟動獨立的工作頁 jobs_standalone.py。
# 12-05 C8（總監）：一支啟動整包——
#   還沒裝（沒有設定檔，或橋樑模式還沒有 .venv）就先自動跑 python install.py --write-config（參數照傳，例如 --port、--bridge-port、--owner）；
#   pane_backend 是 bridge 時另外啟動橋樑與首頁總覽迴圈；角色表還是空的（還沒指派過）就把瀏覽器開到第一次設定精靈。
#   python start.py --stop   停掉這個程式上次啟動的服務（只收自己記下的程序，記在 <資料>\執行中.json）。
import json, os, re, socket, subprocess, sys, time, webbrowser
try:   # 12-10 雙語：黑底視窗跟網頁同一份字典；中文時什麼都不做
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import oss_i18n
    print = oss_i18n.wrap(print)  # noqa: A001
    T = oss_i18n.tr
except ImportError:
    T = str

HERE = os.path.dirname(os.path.abspath(__file__))
# 12-06 C4 重測（總監）：--help 與任何不認得的參數都只印說明、不做任何事（以前會直接安裝並啟動）
FLAGS = {"--dry-run", "--只看看", "--stop", "--no-browser", "--no-wizard", "--write-config", "--restart-web"}
RESTART_REQ = "重啟網站.要求"   # 12-07：放在 執行中.json 旁邊；正在跑的 start.py 看到就只重開網站（橋樑與 AI 格子不動）
VALUED = {"--backend", "--port", "--bridge-port", "--project", "--data", "--owner", "--email", "--studio-root", "--site-root"}
USAGE = """用法（在這個資料夾打）：
  python start.py                    啟動中控台（第一次會先在這個資料夾裡安裝）
  python start.py --port 8011        換網站埠（會寫進設定檔，之後雙擊也用這個埠）
  python start.py --bridge-port 8891 第一次安裝時換橋樑的埠
  python start.py --stop             停掉上次啟動的服務
  python start.py --restart-web      只重開網站（例如改了伺服器程式；橋樑與 AI 格子不動）
  python start.py --dry-run          只說會怎麼啟動，不真的啟動
  python start.py --no-browser       啟動但不自動開瀏覽器
  python start.py --help             只印這段說明
第一次安裝另外可帶：--backend jobs（工作頁模式：只起網站與工作頁，不裝橋樑）、--project 名稱、--data 資料夾、--owner、--email、--studio-root、--site-root（照 install.py）。"""


def bad_args(argv):
    """回 None＝參數都認得；否則回要印的原因。"""
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("-h", "--help", "/?", "-?"):
            return ""
        if a in VALUED:
            if i + 1 >= len(argv) or argv[i + 1].startswith("--"):
                return "%s 後面要接一個值" % a
            i += 2
            continue
        if a not in FLAGS:
            return "不認得的參數：%s" % a
        i += 1
    return None


def find_console():
    for d in (os.environ.get("JOBS_CONSOLE_DIR"), os.path.join(HERE, "console"), os.path.dirname(HERE)):
        if d and os.path.isfile(os.path.join(d, "console_lib.py")) and os.path.isfile(os.path.join(os.path.dirname(d), "files_web_server.py")):
            return d
    return None


def port_busy(bind, port):
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex((bind, port)) == 0


def clean_env():
    """啟動的服務不帶 Herdr 的格子身分；網頁伺服器輸出用 UTF-8。"""
    env = {k: v for k, v in os.environ.items() if not k.startswith("HERDR_")}
    env["HERDR_RESTORE_SKIP"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


# 12-07 重測：一起起的服務只拿這些系統必要的環境變數（白名單），start.py 身上的金鑰、權杖等一律不帶。
# 某個服務真的要別的變數，在設定檔那一項寫 "env_keep": ["名字", …]；名字像金鑰的（KEY、TOKEN、SECRET、PASS、CRED、AUTH）照樣不給。
SERVICE_ENV_KEEP = {"SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "PATH", "PATHEXT", "TEMP", "TMP", "USERPROFILE", "HOMEDRIVE", "HOMEPATH",
                    "USERNAME", "USERDOMAIN", "COMPUTERNAME", "LOCALAPPDATA", "APPDATA", "PROGRAMDATA", "PROGRAMFILES", "PROGRAMFILES(X86)",
                    "PROGRAMW6432", "COMMONPROGRAMFILES", "COMMONPROGRAMFILES(X86)", "COMMONPROGRAMW6432", "PUBLIC", "NUMBER_OF_PROCESSORS",
                    "PROCESSOR_ARCHITECTURE", "OS", "HOME", "LANG", "LC_ALL", "PYTHONUTF8"}
SECRETISH = re.compile(r"KEY|TOKEN|SECRET|PASS|CRED|AUTH|COOKIE|SESSION", re.I)


def service_env(extra=()):
    keep = SERVICE_ENV_KEEP | {str(x).upper() for x in extra if isinstance(x, str) and not SECRETISH.search(x)}
    env = {k: v for k, v in os.environ.items() if k.upper() in keep}
    env["PYTHONIOENCODING"] = "utf-8"
    env["HERDR_RESTORE_SKIP"] = "1"
    return env


def take_lock(console_dir):
    """12-07 重測：幾乎同時點兩次會起兩整套。開頭拿一把排他鎖（start.py 活著就一直拿著；當掉或被關，系統自動放掉）。
    拿不到回 None；鎖檔本身打不開（唯讀、沒權限）回說明字串（12-07 後續：不要誤說成「已經在啟動中」）。"""
    f = os.path.join(os.path.dirname(run_file(console_dir)), "啟動中.lock")
    try:
        os.makedirs(os.path.dirname(f), exist_ok=True)
        fh = open(f, "a+")
    except OSError as e:
        return "啟動鎖檔打不開（%s：%s）：可能被設成唯讀或沒有權限，先看一下這個檔。這次什麼都沒做。" % (type(e).__name__, f)
    try:
        if os.name == "nt":
            import msvcrt
            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        fh.close()
        return None
    return fh


_LOCK = []


def port_arg():
    """命令列的 --port 數字；沒給或不是數字回 None。"""
    a = sys.argv
    v = a[a.index("--port") + 1] if "--port" in a and a.index("--port") + 1 < len(a) else ""
    return int(v) if v.isdigit() and 0 < int(v) < 65536 else None


def apply_port(dry):
    """12-06 C4 驗收 G1：裝好以後再打 --port 也要有效（以前只傳給 install.py，它看到設定檔已存在就不改）。
    跟設定檔不同就寫進設定檔 web.port，之後雙擊啟動也用新的埠；只看看（--dry-run）時不寫檔。"""
    import console_config as cc
    want = port_arg()
    if want is None or cc.load() is None or int(cc.get("web.port", 8001)) == want:
        return want
    if not dry:
        cc.write({"web": {"port": want}})
        print("改用埠 %d：已寫進設定檔，之後雙擊「啟動中控台.cmd」也用這個埠。" % want)
    return want


def console_plan(console_dir, port_override=None):
    """照設定檔組出啟動網站伺服器的指令。回 (指令, 網址)。"""
    sys.dont_write_bytecode = True  # 讀中控台的程式時不在它的資料夾留下快取檔
    sys.path.insert(0, console_dir)
    import console_config as cc
    bind, port = cc.get("web.bind", "127.0.0.1"), int(port_override or cc.get("web.port", 8001))
    email = cc.get("owner.email", "")
    if not email and bind not in ("127.0.0.1", "localhost"):
        # 沒設本人信箱時只認這台電腦直連（總監 12-04），所以伺服器也只聽本機，別台電腦連不進來
        print("設定檔的 web.bind 是 %s，但還沒設本人信箱：這次只聽本機（127.0.0.1）。要讓別台連，先設 owner.email 並接好登入。" % bind)
        bind = "127.0.0.1"
    site = site_dir(cc)
    tools = os.path.dirname(console_dir)
    cmd = [sys.executable, os.path.join(tools, "files_web_server.py"), "--port", str(port), "--bind", bind, "--directory", site]
    if email:
        cmd += ["--zhi-email", email]  # 只有要接對外網址時才需要；只在本機用就不帶
    # 美術審圖站（--art-host 等）屬這台電腦的專案設定，別台第一次裝不帶；設定檔有 web.art_host 才帶（12-08 甲1）
    art, why = art_args(cc)
    if why:
        print(why)
    cmd += art
    return cmd, bind, port, "http://%s:%d/%s/" % ("127.0.0.1" if bind in ("0.0.0.0", "") else bind, port, "控制台")


ART_KEYS = (("art_host", "--art-host"), ("art_dir", "--art-dir"), ("art_store", "--art-store"), ("art_notify", "--art-notify"))


def art_args(cc):
    """設定檔 web.art_host／art_dir／art_store／art_notify → 伺服器的審圖台參數（照 start_files_web_v3.ps1）。回 (參數, 說明或 None)。
    伺服器的規矩：有 --art-host 就一定要 --art-dir（不然整個網站起不來）；--art-store、--art-notify 可有可無。
    所以：沒有 art_host → 什麼都不帶（跟以前一樣）；有 art_host 沒 art_dir → 也不帶，並說明（審圖台不開，中控台照常開）；
    兩個都有 → 帶這兩個，art_store、art_notify 有值才帶。值不是字串或只有空白都當沒寫。"""
    val = {}
    for k, _f in ART_KEYS:
        v = cc.get("web." + k, "")
        val[k] = v.strip() if isinstance(v, str) else ""
    if not val["art_host"]:
        return [], None
    if not val["art_dir"]:
        return [], "設定檔有 web.art_host 但沒有 web.art_dir：審圖台這次不開（中控台照常開）。要開就補上 web.art_dir（例如 _art/<專案>）。"
    out = []
    for k, flag in ART_KEYS:
        if val[k]:
            out += [flag, val[k]]
    return out, None


SITE_DEFAULT = os.path.join(os.path.expanduser("~"), "Downloads", "遠端下載")
_SITE_ERR = []


def site_dir(cc):
    """8001 的網站資料夾（12-07 第三輪）。中控台有 console_config.site_root（功能格B 的 dev-site-root：寫錯丟 SiteRootError）就走它，
    錯誤記下來由 site_problem 照實說；舊版中控台沒有這支時照舊 cc.path，再由 site_problem 自己檢查。
    run_file（--stop 用來找 執行中.json）照功能格B 說的保留 cc.path，不因為網站資料夾不能用就停。"""
    del _SITE_ERR[:]
    if hasattr(cc, "site_root"):
        try:
            return cc.site_root(SITE_DEFAULT)
        except Exception as e:  # noqa: BLE001  SiteRootError（舊版沒有這個類別，不直接引用）
            _SITE_ERR.append(str(e))
            return cc.path("site_root", SITE_DEFAULT) or ""
    try:   # 舊版：get() 把空字串當沒寫、會退回預設位置；寫了空字串要停（跟 site_root 一樣）
        raw = ((cc.load() or {}).get("paths") or {}).get("site_root")
    except Exception:  # noqa: BLE001
        raw = None
    if isinstance(raw, str) and not raw.strip():
        _SITE_ERR.append("寫了空值")
        return ""
    return cc.path("site_root", SITE_DEFAULT)


def site_problem(site):
    """8001 要開的網站資料夾有沒有問題（12-07 第三輪，功能格C 抓到：site_root 寫錯時一鍵開回會靜默開出空網站）。回問題說明或 None。
    先看 console_config.site_root 的檢查（有的話）；再看「完整路徑、資料夾在、裡面有控制台」（site_root 不查有沒有控制台，空網站也要擋）。"""
    if _SITE_ERR:
        return _SITE_ERR[0] if "site_root" in _SITE_ERR[0] else "設定檔的網站資料夾（paths.site_root）不能用：%s" % _SITE_ERR[0]
    try:
        from console_lib import CONSOLE_DIR
    except Exception:  # noqa: BLE001
        CONSOLE_DIR = "控制台"
    if not site or not os.path.isabs(site):
        return "設定檔的網站資料夾（paths.site_root）不是完整路徑：%s" % site
    if not os.path.isdir(site):
        return "網站資料夾不在：%s（檢查設定檔的 paths.site_root）" % site
    if not os.path.isdir(os.path.join(site, CONSOLE_DIR)):
        return "網站資料夾 %s 裡沒有「%s」：設定檔的 paths.site_root 可能寫錯了，開了會是空網站" % (site, CONSOLE_DIR)
    return None


def home_plan(console_dir):
    """首頁總覽 home.json 的產生程式。只在 pane_backend.kind=jobs 或 bridge 時起（Herdr 那台另有自己的排程），
    而且 home_status.py 要是程式格二 12-04 的不靠 Herdr 版（模組裡有 HOME_STATUS_BACKENDS；不 import，只看文字，
    免得舊版在這裡被執行）。回 (指令, None) 或 (None, 不起的理由)。"""
    import console_config as cc
    if cc.pane_backend() not in ("jobs", "bridge"):
        return None, "這台用 %s，首頁總覽照原本的方式產生" % cc.pane_backend()
    path = os.path.join(console_dir, "home_status.py")
    try:
        with open(path, encoding="utf-8") as f:
            new = "HOME_STATUS_BACKENDS" in f.read()
    except OSError:
        return None, "找不到 home_status.py，首頁總覽會顯示「抓不到」"
    if not new:
        return None, "home_status.py 是舊版（要靠 Herdr），不啟動；首頁總覽會顯示「抓不到」"
    return [sys.executable, "-I", path, "--loop", "60"], None


def watchdog_plan(console_dir):
    """看門程式（監看、橋樑的卡進「待我處理」）：橋樑模式才由這裡起（12-07 今晚試跑發現沒起，橋樑卡進不了待我處理）。
    herdr 模式這台另有 console_watchdog.js 在跑，不動。回指令或 None。"""
    import console_config as cc
    if cc.pane_backend() != "bridge":
        return None
    path = os.path.join(console_dir, "pane_backend.py")
    return [sys.executable, "-X", "utf8", path, "watchdog"] if os.path.isfile(path) else None


def services_plan():
    """設定檔 start_services 列的常駐小程式（12-07 一鍵開回整個版面：原本開在 Herdr 服務格裡的產圖監看等）。
    每項 {"name": 名稱, "cmd": [指令…], "cwd": 資料夾}；cmd 第一個寫 python 就用這支 python。只起、不交任何鑰匙。
    回 ([(名稱, 指令, 資料夾)], [不起的理由])。"""
    import console_config as cc
    items = cc.get("start_services", []) or []
    plan, skip = [], []
    if not isinstance(items, list):
        return plan, ["設定檔的 start_services 不是清單，全部不起"]
    for it in items:
        name = str((it or {}).get("name") or "").strip() if isinstance(it, dict) else ""
        cmd = it.get("cmd") if isinstance(it, dict) else None
        cwd = os.path.abspath(os.path.expanduser(str(it.get("cwd") or ""))) if isinstance(it, dict) and it.get("cwd") else ""
        if not name or not isinstance(cmd, list) or not cmd or not all(isinstance(x, str) and x for x in cmd):
            skip.append("start_services 有一項寫法不對（要有 name、cmd 清單），不起：%s" % (name or "（沒名字）"))
            continue
        if not cwd or not os.path.isdir(cwd):
            skip.append("%s：資料夾不在，不起" % name)
            continue
        if cmd[0].lower() in ("python", "python.exe", "py"):
            cmd = [sys.executable] + cmd[1:]
        extra = it.get("env_keep") if isinstance(it.get("env_keep"), list) else []
        plan.append((name, cmd, cwd, extra))
    return plan, skip


def venv_python():
    p = os.path.join(HERE, ".venv", "Scripts", "python.exe") if os.name == "nt" else os.path.join(HERE, ".venv", "bin", "python")
    return p if os.path.isfile(p) else None


def venv_base(py):
    """Windows 的 .venv\\Scripts\\python.exe 是一層啟動程式，會再開真正的 python（第二段重測 12-06：那一層的環境變數一直留著）。
    照 pyvenv.cfg 的 home 直接開真正的 python，設 __PYVENV_LAUNCHER__ 指回 venv 的 python：sys.prefix、site-packages 跟經過啟動程式一樣，少一層行程。
    回 (要執行的 python, 要補的環境變數)；找不到真正的 python 就照舊用 venv 的。"""
    if os.name != "nt" or not py:
        return py, {}
    try:
        with open(os.path.join(os.path.dirname(os.path.dirname(py)), "pyvenv.cfg"), encoding="utf-8") as f:
            home = next((ln.split("=", 1)[1].strip() for ln in f if ln.split("=", 1)[0].strip().lower() == "home"), "")
    except OSError:
        home = ""
    base = os.path.join(home, "python.exe") if home else ""
    return (base, {"__PYVENV_LAUNCHER__": py}) if base and os.path.isfile(base) else (py, {})


def wipe(x):
    """暫存的 bytes／ASCII 字串就地覆寫成 0（CPython 才做；8 字以下不動）。鑰匙交完就覆寫，start.py 自己不再留。"""
    try:
        import ctypes
        if sys.implementation.name != "cpython" or len(x) < 8:
            return
        if isinstance(x, bytes) or (isinstance(x, str) and x.isascii()):
            ctypes.memset(id(x) + sys.getsizeof(x) - len(x) - 1, 0, len(x))
    except Exception:
        pass


def hand_keys(proc, keys):
    """鑰匙從標準輸入（管線）交給子行程：寫一行 JSON 就關（管線在子行程建立後馬上寫完關掉，start.py 這端的代號本來就不給子行程繼承）。
    子行程讀完把標準輸入換成空裝置；環境變數與命令列都沒有鑰匙。寫出去的暫存文字馬上覆寫。"""
    txt = json.dumps(keys) + "\n"
    data = txt.encode("utf-8")
    try:
        proc.stdin.write(data)
        proc.stdin.flush()
    except (OSError, ValueError):
        pass
    finally:
        try:
            proc.stdin.close()
        except (OSError, ValueError):
            pass
        wipe(data)
        wipe(txt)


def bridge_plan(console_dir):
    """橋樑（pane_backend.kind=bridge）。回 (指令, 環境變數補充, 埠, 中控台鑰匙檔) 或 (None, 不起的理由, None, None)。"""
    import console_config as cc
    if cc.pane_backend() != "bridge":
        return None, None, None, None
    vpy, script = venv_python(), os.path.join(console_dir, "bridge", "bridge.py")
    py, lenv = venv_base(vpy)
    if not py or not os.path.isfile(script):
        return None, "橋樑還沒裝好（沒有 .venv 或 console\\bridge）：先打 python install.py --write-config", None, None
    url = str(cc.get("pane_backend.bridge_url", "http://127.0.0.1:8890"))
    port = int(url.rsplit(":", 1)[-1].split("/")[0]) if url.rsplit(":", 1)[-1].split("/")[0].isdigit() else 8890
    home = cc.get("pane_backend.bridge_home") or os.path.dirname(os.path.dirname(str(cc.get("pane_backend.bridge_key_file", ""))))
    if not home:
        return None, "設定檔沒有 pane_backend.bridge_home", None, None
    home = os.path.abspath(os.path.expanduser(home))
    env = dict(lenv, BRIDGE_HOME=home)
    # 12-07 後續（紅線：金鑰只放 secrets）：設定了 bridge_key_file 就用它所在的資料夾當橋樑的鑰匙資料夾，所有鑰匙檔都寫在那裡
    vk = str(cc.get("pane_backend.bridge_key_file", "") or "")
    kdir = os.path.dirname(os.path.abspath(os.path.expanduser(vk))) if vk else os.path.join(home, "state")
    if vk:
        env["BRIDGE_KEY_DIR"] = kdir
    sec = cc.path("secrets_dir", "")   # 金鑰資料夾：格子一律禁讀（開發級的格本來就擋不住，這是給只看／改檔兩級與 Codex 格）
    if sec:
        env["BRIDGE_DENY_READ"] = sec
    return [py, "-I", "-X", "utf8", script, "--port", str(port)], env, port, os.path.join(kdir, "console.key")


def roles_empty(env_extra):
    """橋樑角色表還沒有任何角色＝還沒做過第一次設定。"""
    try:
        with open(os.path.join(env_extra["BRIDGE_HOME"], "roles.json"), encoding="utf-8") as f:
            return not json.load(f).get("roles")
    except (OSError, ValueError, KeyError):
        return True


def run_file(console_dir):
    import console_config as cc
    base = cc.path("site_root", None)
    return os.path.join(os.path.dirname(base) if base else HERE, "執行中.json")


def stop_recorded(console_dir):
    """--stop：只收上次自己啟動、記在 執行中.json 的程序（整棵）。"""
    f = run_file(console_dir)
    try:
        with open(f, encoding="utf-8") as fh:
            rec = json.load(fh)
        pids = [int(x) for x in rec.get("pids", [])]
        sup = int(rec.get("supervisor") or 0)
    except (OSError, ValueError, TypeError):
        print("沒有找到執行紀錄（%s），沒有要停的。" % f)
        return 0
    # 12-07 重測：start.py 會自動重開網站，先收 start.py 自己（整棵），它就不會把剛收掉的網站又開回來；再收紀錄裡的每一支
    order = ([sup] if sup and sup != os.getpid() else []) + [x for x in pids if x != sup]
    for pid in order:
        r = subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
        print("停 %s%s：%s" % (pid, "（start.py 本身）" if pid == sup else "", "好" if r.returncode == 0 else "已經不在"))
    left = order
    for _ in range(25):   # 最多等 5 秒確認都結束
        left = [x for x in order if pid_alive(x)]
        if not left:
            break
        time.sleep(0.2)
    if left:
        print("還有程序沒結束：%s。執行紀錄留著，可以再打一次 python start.py --stop。" % "、".join(map(str, left)))
        return 1
    os.replace(f, f + ".old")
    print("全部停了，沒有留下程序。")
    return 0


def leftover(console_dir):
    """執行中.json 記的程序裡，還活著、而且是在那次啟動前後建立的（不是剛好拿到同號的別的程式）。記錄的 start.py 本身也算。"""
    try:
        with open(run_file(console_dir), encoding="utf-8") as fh:
            rec = json.load(fh)
        pids = [int(x) for x in rec.get("pids", [])] + ([int(rec["supervisor"])] if rec.get("supervisor") else [])
        at = time.mktime(time.strptime(str(rec.get("at")), "%Y-%m-%d %H:%M:%S"))
    except (OSError, ValueError, TypeError, KeyError, OverflowError):
        return []
    out = []
    for pid in pids:
        if pid == os.getpid():
            continue
        try:
            import psutil
            ct = psutil.Process(pid).create_time()
        except ImportError:
            ct = at if pid_alive(pid) else None   # 沒有 psutil：活著就算（寧可多擋一次，也不多起一套）
        except Exception:  # noqa: BLE001 -- 已經不在、或讀不到
            ct = None
        if ct is not None and ct <= at + 120:
            out.append(pid)
    return out


def pid_alive(pid):
    if os.name != "nt":
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False
    r = subprocess.run(["tasklist", "/FI", "PID eq %d" % pid, "/FO", "CSV", "/NH"], capture_output=True, encoding="mbcs", errors="replace")
    return ('"%d"' % pid) in (r.stdout or "")


def restart_web(console_dir, wait=30):
    """--restart-web：留一張要求給正在跑的 start.py（它每秒看一次），等它收下、網站的埠重新開起來。"""
    rf = run_file(console_dir)
    if not os.path.isfile(rf):
        print("沒有在跑的中控台（找不到 %s）；直接打 python start.py 啟動。" % rf)
        return 1
    req = os.path.join(os.path.dirname(rf), RESTART_REQ)
    t0 = time.time()
    with open(req, "w", encoding="utf-8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S"))
    while time.time() - t0 < wait:
        if not os.path.exists(req):
            break
        time.sleep(0.5)
    else:
        try:
            os.replace(req, req + ".沒人收")
        except OSError:
            pass
        print("%d 秒內沒有人收下要求：start.py 可能不在跑（或是舊版）。網站沒有重開。" % wait)
        return 1
    import console_config as cc
    bind, port = cc.get("web.bind", "127.0.0.1"), int(cc.get("web.port", 8001))
    while time.time() - t0 < wait:
        try:
            with open(rf, encoding="utf-8") as f:
                rec = json.load(f)
        except (OSError, ValueError):
            rec = {}
        if float(rec.get("web_restarted_ts") or 0) >= t0 and port_busy(bind, port):   # 是這次要求之後重開的（不是上一次的紀錄）
            print("網站已重開（%s），埠 %d。" % (rec["web_restarted_at"], port))
            return 0
        time.sleep(0.5)
    print("要求已收下，但 %d 秒內網站的埠還沒開；看 start.py 那個視窗的訊息。" % wait)
    return 1


def ensure_installed(console_dir):
    """沒有設定檔、或橋樑模式還沒有 .venv：自動跑 install.py --write-config（參數照傳）。回 True＝可以繼續。
    12-10 OSS-2：這次真的跑了安裝就記在 _FRESH，jobs 模式用它決定第一次開到設定精靈。"""
    cfg = os.environ.get("CONSOLE_CONFIG") or os.path.join(console_dir, "console_config.json")
    need = not os.path.isfile(cfg)
    if not need:
        import console_config as cc
        if cc.load() is None:  # 設定檔在但讀不懂：停下來，不要默默退回這台開發機的預設路徑
            print("設定檔讀不懂：%s；先把它送資源回收筒再打一次 python start.py（會重新安裝；網站與資料資料夾已有的檔不會被覆蓋）。" % cfg)
            return False
        need = cc.pane_backend() == "bridge" and not venv_python()
    if not need:
        return True
    print("第一次啟動：先安裝（python install.py --write-config）\n", flush=True)
    _FRESH.append(1)
    passthru = [a for a in sys.argv[1:] if a not in ("--dry-run", "--只看看", "--no-browser")]
    r = subprocess.run([sys.executable, os.path.join(HERE, "install.py"), "--write-config"] + passthru, env=clean_env())
    print()
    return r.returncode == 0


_FRESH = []


def wizard_pending(console_dir):
    """jobs 模式（12-10 OSS-2）：這次剛安裝、或還沒開過精靈（資料夾旁沒有 精靈看過.txt）＝要開到第一次設定精靈。"""
    return bool(_FRESH) or not os.path.isfile(os.path.join(os.path.dirname(run_file(console_dir)), "精靈看過.txt"))


def mark_wizard(console_dir):
    try:
        with open(os.path.join(os.path.dirname(run_file(console_dir)), "精靈看過.txt"), "w", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S") + " start.py 開過第一次設定精靈\n")
    except OSError:
        pass


def stop(p):
    """整棵收掉（home_status 每一輪會叫別的小程式）。"""
    if p and p.poll() is None:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
        else:
            p.terminate()


def jobs_plan():
    port = int(os.environ.get("JOBS_PORT") or 8795)
    # 公開包裡本程式在最上層、jobs 在 console\jobs\；開發時兩者在同一個資料夾
    here = next((d for d in (HERE, os.path.join(HERE, "console", "jobs")) if os.path.isfile(os.path.join(d, "jobs_standalone.py"))), HERE)
    return [sys.executable, "-I", os.path.join(here, "jobs_standalone.py"), str(port)], "127.0.0.1", port, "http://127.0.0.1:%d/" % port


def main():
    why = bad_args(sys.argv[1:])
    if why is not None:
        for s in (sys.stdout, sys.stderr):
            try:
                s.reconfigure(encoding="utf-8")
            except AttributeError:
                pass
        print((why + "；什麼都沒做。\n\n" if why else "") + USAGE)
        return 0 if why == "" else 2
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except AttributeError:
            pass
    dry = "--只看看" in sys.argv or "--dry-run" in sys.argv
    console_dir = find_console()
    home_cmd = b_cmd = w_cmd = None
    s_plan, s_skip = [], []
    b_env = b_port = ckey = None
    if console_dir:
        sys.dont_write_bytecode = True
        sys.path.insert(0, console_dir)
        if "--stop" in sys.argv:
            return stop_recorded(console_dir)
        if "--restart-web" in sys.argv:
            return restart_web(console_dir)
        if not dry:
            lk = take_lock(console_dir)
            if isinstance(lk, str):
                print(lk)
                return 1
            if lk is None:
                print("中控台已經在啟動中（或已經開著）：另一個 start.py 拿著啟動鎖。這次什麼都沒做。要重來先 python start.py --stop。")
                return 0
            _LOCK.append(lk)
            left = leftover(console_dir)
            if left:   # 12-07 後續：上次的 start.py 被關掉、它起的程式還在跑。再起一套就會多一套（鎖管不到）
                import console_config as cc
                wb, wp = cc.get("web.bind", "127.0.0.1"), int(cc.get("web.port", 8001))
                if port_busy(wb, wp):
                    print("中控台已經開著：上次啟動的那套還在跑（網站在埠 %d），這次不重起。要整套重開先 python start.py --stop。" % wp)
                else:
                    print("上次啟動的那套還有 %d 個程式在跑（啟動它的 start.py 已經不在、網站沒在聽），這次不重起，免得多一套。先 python start.py --stop 收掉再開。" % len(left))
                return 0
        if not dry and not ensure_installed(console_dir):
            print("安裝沒有完成（上面有原因），先處理再打一次 python start.py。")
            return 1
        cmd, bind, port, url = console_plan(console_dir, apply_port(dry))
        bad_site = site_problem(cmd[cmd.index("--directory") + 1])
        if bad_site:
            print("%s。這次什麼都沒起。" % bad_site)
            if not dry:
                return 1
        what = "中控台網站"
        import console_config as cc
        jobs_mode = cc.pane_backend() == "jobs"
        home_cmd, why = home_plan(console_dir)   # 12-10 OSS（程式格二）：工作頁模式也起首頁總覽（OSS-1 已讓它不碰 Herdr）；沒起的話首頁一直「首頁資料準備中」
        if jobs_mode:
            what = "中控台網站與工作頁（工作頁模式，不靠 Herdr 與橋樑）"
            if "--no-wizard" not in sys.argv and wizard_pending(console_dir):
                url = "http://127.0.0.1:%d/__setup/wizard" % port
        b_cmd, b_env, b_port, ckey = bridge_plan(console_dir)
        w_cmd = watchdog_plan(console_dir) if b_cmd else None
        s_plan, s_skip = services_plan() if b_cmd else ([], [])   # 服務只在橋樑模式起（Herdr 模式照舊由 Herdr 的服務格起）
        if b_cmd and roles_empty(b_env) and "--no-wizard" not in sys.argv:
            url = "http://127.0.0.1:%d/__setup/wizard" % port  # 還沒指派過角色：先到第一次設定精靈（功能格 A 的精靈；舊的 /__setup/page 照舊保留）
    else:
        cmd, bind, port, url = jobs_plan()
        what = "工作頁（這個資料夾只有工作底層，沒有整套中控台）"
        why = None
    show = lambda c: " ".join('"%s"' % x if " " in x else x for x in c)
    print("要啟動：%s" % what)
    print("網址：%s" % url)
    if console_dir:
        print("首頁總覽：%s" % ("每 60 秒更新一次" if home_cmd else why))
        if b_cmd:
            print("橋樑（AI 格子）：http://127.0.0.1:%d（本人用的網址含鑰匙，不印在這裡：在 %s，只在這台開，不要貼給別人）" % (b_port, os.path.join(b_env.get("BRIDGE_KEY_DIR") or os.path.join(b_env["BRIDGE_HOME"], "state"), "owner_url.txt")))
        elif isinstance(b_env, str):
            print("橋樑：%s" % b_env)
        if w_cmd:
            print("看門程式：一起起（監看與橋樑的卡）")
        for name, _c, _d, _e in s_plan:
            print("一起起：%s" % name)
        for w in s_skip:
            print("不起：%s" % w)
    if dry:
        print("指令：%s" % show(cmd))
        if home_cmd:
            print("總覽指令：%s" % show(home_cmd))
        if b_cmd:
            print("橋樑指令：%s" % show(b_cmd))
        if w_cmd:
            print("看門程式指令：%s" % show(w_cmd))
        for name, c, d, _e in s_plan:
            print("%s：%s（在 %s）" % (name, show(c), d))
        print("（只看看，沒有真的啟動）")
        return 0
    if port_busy(bind, port):
        print("埠 %d 已經有程式在用：可能中控台已經開著了，直接開網址看看；不是的話先關掉佔用的程式（或 python start.py --stop），或在這個資料夾打 python start.py --port 8011 換一個埠。" % port)
        print("沒有自動開瀏覽器（不確定佔用的是不是這套中控台）；確定是的話自己開：%s" % url)
        return 0
    procs = []
    bp = None
    # 兩把鑰匙（第二段重測 12-06 改）：不再走環境變數，從標準輸入交（hand_keys）。中控台鑰匙給橋樑、網站、首頁迴圈；
    # 本人簽章鑰匙只給橋樑與網站。沿用已經在跑的橋樑時兩把都沒有（AI 視窗讀不到橋樑、外部本人的動作會寫「沒有本人簽章鑰匙」）。
    keys = {}
    if b_cmd:
        if port_busy("127.0.0.1", b_port):
            print("橋樑的埠 %d 已經有程式在用：沿用它（如果不是橋樑，先關掉佔用的程式）。中控台鑰匙對不上時 AI 視窗的看畫面／送字會失敗，先 python start.py --stop 再開一次。" % b_port)
        else:
            t0 = time.time()
            # 橋樑的輸出寫進它自己的 state 資料夾；輸出被導走時橋樑不印本人鑰匙網址，改寫鑰匙資料夾的 owner_url.txt（只限本人讀）
            blog = os.path.join(b_env["BRIDGE_HOME"], "state", "橋樑輸出.log")
            os.makedirs(os.path.dirname(blog), exist_ok=True)
            import secrets
            # 中控台鑰匙與本人簽章鑰匙（12-06 C8 第二段，總監裁決 A）：每次啟動重產，不落檔、不進環境變數與命令列。
            keys = {"console_key": secrets.token_urlsafe(18), "owner_sign": secrets.token_urlsafe(32)}
            bp = subprocess.Popen(b_cmd, env=dict(clean_env(), BRIDGE_KEYS_STDIN="1", **b_env), stdin=subprocess.PIPE,
                                  stdout=open(blog, "w", encoding="utf-8"), stderr=subprocess.STDOUT)
            hand_keys(bp, keys)
            procs.append(bp)
            for _ in range(75):  # 最多等 15 秒：橋樑的埠開了才算起來了
                if bp.poll() is not None:
                    print("橋樑沒有起來（結束碼 %s）；網站照常啟動，AI 格子要等橋樑處理好。" % bp.returncode)
                    break
                if port_busy("127.0.0.1", b_port):
                    break
                time.sleep(0.2)
    srv_env = dict(clean_env(), **({"BRIDGE_KEYS_STDIN": "1"} if keys else {}))
    if console_dir:
        try:  # site_paths.py 只看環境變數 STUDIO_ROOT：照設定檔給，別台才不會退回這台的預設資料夾
            import console_config as cc
            srv_env["STUDIO_ROOT"] = cc.path("studio_root", srv_env.get("STUDIO_ROOT", ""))
        except Exception:
            pass
    def launch_web():
        """起網站並交兩把鑰匙；回 (程序, 有沒有起來)。最多等 10 秒埠開。重開網站（--restart-web、自己結束）也走這裡。"""
        q = subprocess.Popen(cmd, env=srv_env, stdin=subprocess.PIPE if keys else None)
        if keys:
            hand_keys(q, keys)
        for _ in range(50):  # 最多等 10 秒
            if q.poll() is not None:
                return q, False
            if port_busy(bind, port):
                break
            time.sleep(0.2)
        return q, True

    p, up = launch_web()
    procs.append(p)
    if not up:
        print("啟動失敗（結束碼 %s）。把上面的訊息照實回報。" % p.returncode)
        for q in procs:
            stop(q)
        return 1
    hp = None
    if home_cmd:
        try:
            hp = subprocess.Popen(home_cmd, env=dict(clean_env(), **({"BRIDGE_KEYS_STDIN": "1"} if keys else {})), cwd=console_dir,
                                  stdin=subprocess.PIPE if keys else None)
            if keys:
                hand_keys(hp, {"console_key": keys["console_key"]})   # 首頁迴圈只要中控台鑰匙（讀各格額度）
            procs.append(hp)
        except OSError as ex:
            print("首頁總覽沒有起來（%s）；網站照常可用，總覽會顯示「抓不到」。" % ex)
    if w_cmd:
        try:
            wp = subprocess.Popen(w_cmd, env=dict(clean_env(), **({"BRIDGE_KEYS_STDIN": "1"} if keys else {})), cwd=console_dir,
                                  stdin=subprocess.PIPE if keys else None)
            if keys:
                hand_keys(wp, {"console_key": keys["console_key"]})   # 看門程式只要中控台鑰匙（讀格子、送提醒）
            procs.append(wp)
        except OSError as ex:
            print("看門程式沒有起來（%s）；橋樑的卡不會進待我處理。" % ex)
    if s_plan:
        logdir = os.path.join(os.path.dirname(run_file(console_dir)), "服務紀錄")
        os.makedirs(logdir, exist_ok=True)
        for name, c, d, extra in s_plan:
            try:
                lf = open(os.path.join(logdir, re.sub(r'[\\/:*?"<>|]', "_", name) + ".log"), "a", encoding="utf-8")
                procs.append(subprocess.Popen(c, cwd=d, env=service_env(extra), stdin=subprocess.DEVNULL, stdout=lf, stderr=subprocess.STDOUT,
                                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)))
            except OSError as ex:
                print("%s 沒有起來（%s）" % (name, ex))
    # 12-07：網站要能單獨重開（--restart-web、網站自己結束），兩把鑰匙留在 start.py 的記憶體裡，到 start.py 結束才覆寫清掉。
    # 仍然不落檔、不進環境變數與命令列；橋樑、首頁迴圈、看門程式、服務都不再拿到新的。
    if url.endswith("/__setup/wizard"):  # 精靈（功能格 A，dev-wizard）還沒併進這一版時，改開舊的第一次設定頁
        import urllib.request, urllib.error
        try:
            urllib.request.urlopen(url, timeout=5).close()
        except urllib.error.HTTPError as ex:
            if ex.code == 404:
                url = url[:-len("wizard")] + "page"
                print("這一版還沒有新的設定精靈，改開第一次設定頁。")
                print("網址：%s" % url)
        except Exception:
            pass
        if console_dir:
            mark_wizard(console_dir)
    rec = {"pids": [q.pid for q in procs], "at": time.strftime("%Y-%m-%d %H:%M:%S"), "url": url,
           "supervisor": os.getpid()}   # --stop 先收這支，免得它把網站又開回來

    def write_run():
        if console_dir:
            try:
                with open(run_file(console_dir), "w", encoding="utf-8") as f:
                    json.dump(rec, f, ensure_ascii=False)
            except OSError:
                pass
    write_run()
    print("已啟動。這個視窗不要關；要結束按 Ctrl+C（或另開視窗打 python start.py --stop）。")
    if "--no-browser" not in sys.argv:
        webbrowser.open(url)
    req = os.path.join(os.path.dirname(run_file(console_dir)), RESTART_REQ) if console_dir else None
    if req and os.path.exists(req):
        os.replace(req, req + ".舊的")   # 上次留下沒人收的要求，不算這次的
    web_i, recent, gave_up = procs.index(p), [], False
    try:
        while True:
            try:
                rc = p.wait(timeout=1)
            except subprocess.TimeoutExpired:
                rc = None
            asked = bool(req) and os.path.exists(req)
            if rc is None and not asked:
                continue
            if gave_up and not asked:   # 已停止自動重開：網站不開，橋樑與格子照常；等本人看過再 --restart-web
                time.sleep(1)
                continue
            if asked:
                try:
                    os.replace(req, req + ".收到")
                except OSError:
                    pass
                gave_up, recent = False, []
                print("%s 收到重啟網站的要求：只重開網站，橋樑與 AI 格子不動。" % time.strftime("%H:%M:%S"))
                stop(p)
                for _ in range(50):
                    if not port_busy(bind, port):
                        break
                    time.sleep(0.2)
            else:
                now = time.time()
                recent = [t for t in recent if now - t < 3600]
                if len(recent) >= MAX_WEB_RESTARTS:
                    # 12-07 重測：以前這裡整個 start.py 結束，橋樑與格子跟著全關。改成只停網站的自動重開，其他照常。
                    gave_up = True
                    msg = ("網站一小時內當了 %d 次，已停止自動重開；橋樑與 AI 格子都還在。看過原因後打 python start.py --restart-web 重開網站。"
                           % (len(recent) + 1))
                    print("%s %s（這次結束碼 %s）" % (time.strftime("%H:%M:%S"), msg, rc), flush=True)
                    rec.update(web_stopped=time.strftime("%Y-%m-%d %H:%M:%S"), web_stopped_why=msg)
                    write_run()
                    card_web_stopped(console_dir, msg)
                    continue
                recent.append(now)
                print("%s 網站自己結束了（結束碼 %s），自動重開（這小時第 %d 次）。" % (time.strftime("%H:%M:%S"), rc, len(recent)))
            try:
                p, up = launch_web()
            except OSError as ex:   # 起不來也算當一次，下一輪照次數規則處理
                print("網站起不來（%s）" % type(ex).__name__)
                p, up = subprocess.Popen([sys.executable, "-c", "raise SystemExit(1)"]), False
            procs[web_i] = p
            rec.pop("web_stopped", None)
            rec.pop("web_stopped_why", None)
            rec.update(pids=[q.pid for q in procs], web_restarted_at=time.strftime("%Y-%m-%d %H:%M:%S"), web_restarted_ts=time.time())
            write_run()
            print("網站%s。" % ("已重開" if up else "沒有起來（結束碼 %s）" % p.returncode))
    except KeyboardInterrupt:
        return 0
    finally:
        for q in reversed(procs):
            stop(q)
        for v in keys.values():   # start.py 結束：鑰匙覆寫、清掉
            wipe(v)
        keys.clear()


MAX_WEB_RESTARTS = 3   # 網站自己結束時，一小時內最多自動重開幾次


def card_web_stopped(console_dir, msg):
    """網站停止自動重開：送一張決定題卡進總監專案的「待我處理」（console_show 直接寫資料檔，網站沒開也寫得進去；網站重開後看得到）。
    送不出去只印一行，不影響其他。"""
    try:
        import console_config as cc
        r = subprocess.run([sys.executable, os.path.join(console_dir, "console_show.py"), cc.director(), "--ask", msg,
                            "--options", "我來看", "知道了", "--title", "網站停止自動重開", "--no-pin",
                            "--context", "start.py 視窗有每次的結束碼；橋樑與格子沒有受影響"],
                           cwd=console_dir, capture_output=True, timeout=30, env=dict(clean_env(), PYTHONIOENCODING="utf-8"))
        if r.returncode != 0:
            print("提醒卡沒送出：%s" % (r.stderr or r.stdout or b"").decode("utf-8", "replace").strip().splitlines()[-1:], flush=True)
    except Exception as ex:  # noqa: BLE001
        print("提醒卡沒送出（%s）；上面那行就是提醒。" % type(ex).__name__)


BUSY_LINE = "設定檔正被別的程式使用（可能中控台正在存設定），請稍後再執行一次。這次沒有改設定。"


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
