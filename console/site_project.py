"""把一個專案登記到首頁：projects.json 加一筆＋建 <網站資料夾>\\<專案>\\控制台\\data 骨架（只補缺的，不覆蓋）。

12-06 C4 驗收 G2：精靈第 2 步加的專案資料夾要出現在首頁，不能只有 console_init.py 才做得到
（正式環境不跑 console_init.py；這支不複製頁面、不碰對話以外的既有檔）。骨架跟 install.py 的 site_plan 同一套，
另外補 milestones.json、recall.json（總監那筆）讓頁面讀得到、不出 404 紅字（G4、G5）。

只在設定檔明寫了 paths.site_root（或環境變數 CONSOLE_ROOT）是完整路徑時才動手；
落在開發用電腦真資料的位置（~\\Downloads\\遠端下載、dev_defaults.json 記的工作室資料夾，存在時）一律不寫。
"""
import json
import os
import unicodedata

import console_config as _cfg
from console_lib import CONSOLE_DIR, DataLock, lead_line

COLORS = ["#5b9bf0", "#e68aa8", "#5fbf8a", "#b48ef0", "#e0905f"]
BAD_NAME = set('<>:"/\\|?*')
WELCOME = "這裡是專案控制台。左邊直接打字跟我說話；右邊是我要你看的圖、文件和要你決定的事，在右邊按的每一下我都收得到，不用另外通知。"


def _forbidden():
    roots = [os.path.join(os.path.expanduser("~"), "Downloads", "遠端下載"), _cfg.dev_root_or_none() or ""]   # 12-09：開發機的位置讀 dev_defaults.json
    return [r for r in roots if r and os.path.isdir(r)]


def _inside(path, root):
    a, b = os.path.normcase(os.path.realpath(path)), os.path.normcase(os.path.realpath(root))
    try:
        return os.path.commonpath([a, b]) == b
    except ValueError:
        return False


def site_root():
    """回 (網站資料夾, 錯誤)。只認明寫的完整路徑，不退回任何預設位置。"""
    env = os.environ.get("CONSOLE_ROOT")
    raw = env if env else (_cfg.path("site_root", None) if isinstance(_cfg.get("paths.site_root"), str) else None)
    if not raw or not os.path.isabs(raw):
        return None, "設定檔沒有寫網站資料夾（paths.site_root），沒登記到首頁"
    for bad in _forbidden():
        if _inside(raw, bad):
            return None, "網站資料夾在 %s 底下，這台不由精靈登記首頁專案" % bad
    if not os.path.isdir(os.path.join(raw, CONSOLE_DIR)):
        return None, "網站資料夾裡還沒有「%s」（先跑過安裝），沒登記到首頁" % CONSOLE_DIR
    return raw, None


# Windows 保留的裝置名（微軟文件「Naming Files, Paths, and Namespaces」的完整清單，另加 CONIN$、CONOUT$、CLOCK$）：
# 這些當資料夾名建得出來，但之後刪不掉或開不了。比對不分大小寫，點以前的部分（去掉結尾空白）算數，所以 nul.txt、CON .md 也擋。
_SUP = ["¹", "²", "³"]   # 上標 ¹ ² ³
WINDOWS_RESERVED = frozenset(["CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$", "CLOCK$"]
                             + ["%s%s" % (p, n) for p in ("COM", "LPT") for n in [str(i) for i in range(10)] + _SUP])
DEVICE = WINDOWS_RESERVED   # 舊名，保留給既有呼叫


# 名字只收明確的字元（12-06 總監：不再逐個補黑名單）：Unicode 相容正規化（NFKC）之後，每個字都要是
# 文字（L 類，但去掉下面「預設看不見」的那些）、數字（N 類）、一般空格，或 NAME_SYMBOLS 裡的少數符號。
# 現況（12-06 寫明）：
#   ・只有符號的名字擋；同一個名字混用拉丁／西里爾／希臘字母擋（形似字）。單一文字系統（全俄文、全希臘文）與中文加英數照常可以。
#   ・整個名字都換成另一種文字系統的形似字、正規化後跟既有專案只差形似字的（例如已有 ABC，再開全用西里爾字母拼的 АВС）不另外比對，不擋。
#   ・需要組合記號的文字（天城文、泰文等）因為組合記號不在允許的類別裡，會被擋。
NAME_SYMBOLS = frozenset("-_.()[]&+'!,#@~·・、「」『』【】《》〈〉—–")
# Unicode 的 Default_Ignorable_Code_Point（畫面上不顯示的字）：韓文填充字 U+115F、U+1160、U+3164、U+FFA0 是「文字」類卻看不見，
# 變體選擇字 U+FE00～FE0F、U+034F 等是組合記號；一律擋。
_IGNORABLE = [(0x00AD, 0x00AD), (0x034F, 0x034F), (0x061C, 0x061C), (0x115F, 0x1160), (0x17B4, 0x17B5), (0x180B, 0x180F),
              (0x200B, 0x200F), (0x202A, 0x202E), (0x2060, 0x206F), (0x3164, 0x3164), (0xFE00, 0xFE0F), (0xFEFF, 0xFEFF),
              (0xFFA0, 0xFFA0), (0xFFF0, 0xFFF8), (0x1BCA0, 0x1BCA3), (0x1D173, 0x1D17A), (0xE0000, 0xE0FFF)]


def _ignorable(c):
    o = ord(c)
    return any(a <= o <= b for a, b in _IGNORABLE)


def clean_name(name):
    """名字的標準寫法：NFKC（全形英數字與全形空白、不換行空白變一般寫法）、去掉頭尾空白、連續空白併成一格。"""
    return " ".join(unicodedata.normalize("NFKC", str(name or "")).split()) if name else ""


def _name_char_ok(c):
    if c == " " or c in NAME_SYMBOLS:
        return True
    return unicodedata.category(c)[0] in ("L", "N") and not _ignorable(c)


_SCRIPTS = {"LATIN": "拉丁", "CYRILLIC": "西里爾", "GREEK": "希臘"}


def _mixed_script(s):
    """同一個名字裡用了兩種以上的拉丁／西里爾／希臘字母就回那幾種的中文名（形似字擋法，12-06 總監）；
    只用一種、或中文加英數字都回 []。只比字母，數字與符號不算。"""
    got = []
    for c in s:
        if unicodedata.category(c)[0] != "L":
            continue
        head = unicodedata.name(c, "").split(" ")[0]
        if head in _SCRIPTS and _SCRIPTS[head] not in got:
            got.append(_SCRIPTS[head])
    return got if len(got) > 1 else []


def check_name(name):
    """專案名能不能當資料夾名與首頁名。回問題（白話）或 None。不丟例外。
    名字要已經是 clean_name 的標準寫法（呼叫的人可以先 clean_name 再檢查），而且每個字都要在允許的類別裡。"""
    if not isinstance(name, str) or not name.strip():
        return "專案名稱不能是空的"
    if any(ord(c) < 32 or ord(c) == 127 for c in name):
        return "專案名稱不能有看不見的控制字元"
    nk = unicodedata.normalize("NFKC", name)
    hid = [c for c in name + nk if _ignorable(c) or unicodedata.category(c) in ("Cf", "Cc", "Co", "Cs", "Cn", "Zl", "Zp")
           or (unicodedata.category(c) == "Zs" and c != " " and unicodedata.normalize("NFKC", c) != " ")]
    if hid:   # 零寬字元、方向控制字元、變體選擇字、韓文填充字等（12-06）
        return "專案名稱不能有看不見的字元（零寬字元、方向控制字元等，這次是 U+%04X）：看起來會跟別的名字一樣，請拿掉再打一次" % ord(hid[0])
    if not clean_name(name):
        return "專案名稱不能是空的（只有空白）"
    shown = name if len(name) <= 40 else name[:40] + "…"
    if set(name) & BAD_NAME or name.startswith((".", "_")) or name == CONSOLE_DIR or len(name) > 40:
        return "專案名稱不能用：%s（不能有 < > : \" / \\ | ? *，不能用點或底線開頭，不能叫「%s」，最多 40 字）" % (shown, CONSOLE_DIR)
    if name.endswith((".", " ")):   # Windows 會把結尾的點與空白去掉，資料夾名就跟登記的名字對不上
        return "專案名稱的結尾不能是點或空白：「%s」" % name
    if name.split(".")[0].rstrip(" ").upper() in WINDOWS_RESERVED:   # CON、nul.txt、COM1.md 這類是 Windows 的裝置名，建得出來但刪不掉
        return "專案名稱不能用 Windows 的保留名（CON、PRN、AUX、NUL、CONIN$、CONOUT$、COM0～9、LPT0～9 等，加副檔名也不行）：%s" % name
    bad = [c for c in nk if not _name_char_ok(c)]
    if bad:
        return "專案名稱只能用文字、數字、空格和這些符號：%s；「%s」（U+%04X）不能用" % (" ".join(sorted(NAME_SYMBOLS)), bad[0], ord(bad[0]))
    if not any(unicodedata.category(c)[0] in ("L", "N") for c in nk):
        return "專案名稱至少要有一個文字或數字（只有符號的「%s」不行）" % name
    mixed = _mixed_script(nk)
    if mixed:
        return "專案名稱不能在同一個名字裡混用%s字母（形似字，例如拉丁 a 和西里爾 а 看起來一樣）：「%s」" % ("、".join(mixed), name)
    if clean_name(name) != name:
        return "專案名稱請寫成「%s」（全形英數字、全形或不換行空白、頭尾空白、連續空白會統一成一般寫法，避免看起來一樣卻是兩個名字）" % clean_name(name)
    return None


def skeleton(root, path, home=False):
    """建 <root>\\<path>\\控制台\\data 骨架，只補缺的。回新建幾個檔。"""
    data = os.path.join(root, path, CONSOLE_DIR, "data")
    os.makedirs(os.path.join(data, "items"), exist_ok=True)
    made = 0
    files = [("feed.jsonl", ""), ("alive.json", "{}\n"), ("docs.json", "[]\n"), ("assets.json", "[]\n"), ("tasks.json", "[]\n"),
             ("milestones.json", '{"milestones": []}\n')]
    if home:
        files.append(("recall.json", "{}\n"))
    with DataLock(data):
        chat = os.path.join(data, "chat.jsonl")
        if not os.path.isfile(chat) or os.path.getsize(chat) == 0:
            with open(chat, "ab") as f:
                f.write((json.dumps(lead_line(WELCOME), ensure_ascii=False) + "\n").encode("utf-8"))
            made += 1
        for name, body in files:
            p = os.path.join(data, name)
            if os.path.exists(p):
                continue
            with open(p + ".tmp", "w", encoding="utf-8", newline="\n") as f:
                f.write(body)
            os.replace(p + ".tmp", p)
            made += 1
    return made


def name_key(name):
    """比名字用：Unicode 相容正規化（全形→半形、合成字統一）、拿掉看不見的字、頭尾與連續空白統一、
    去掉結尾的點與空白（Windows 會去掉）、不分大小寫。正規化後一樣就算同一個專案（12-06）。"""
    s = "".join(c for c in unicodedata.normalize("NFKC", str(name or "")) if not _ignorable(c) and unicodedata.category(c) not in ("Cf", "Mn", "Me"))
    return " ".join(s.split()).rstrip(" .").casefold()


def same_project(root, a, b):
    """a、b 是不是網站資料夾 root 裡的同一個專案：名字照 name_key 一樣，或資料夾解析後是同一個位置（Windows 不分大小寫）。"""
    if name_key(a) == name_key(b):
        return True
    try:
        return os.path.normcase(os.path.realpath(os.path.join(root, a))) == os.path.normcase(os.path.realpath(os.path.join(root, b)))
    except (OSError, ValueError):
        return False


def find_registered(root, name, projects):
    """projects.json 裡跟 name 是同一個專案的那筆（比 path 與 name 兩欄），沒有回 None。"""
    for p in projects:
        if isinstance(p, dict) and ((isinstance(p.get("path"), str) and same_project(root, name, p["path"]))
                                    or (isinstance(p.get("name"), str) and name_key(p["name"]) == name_key(name))):
            return p
    return None


def find_folder(root, name):
    """網站資料夾裡跟 name 是同一個專案的現有資料夾或檔名，沒有回 None。"""
    try:
        entries = os.listdir(root)
    except OSError:
        return None
    return next((e for e in entries if same_project(root, name, e)), None)


def given_root(raw):
    """呼叫的人明給的網站資料夾（套模板用）：要完整路徑、裡面要有「控制台」。不套用開發機的保護，因為是明給的。"""
    if not raw or not os.path.isabs(raw):
        return None, "網站資料夾要給完整路徑：%s" % raw
    if not os.path.isdir(os.path.join(raw, CONSOLE_DIR)):
        return None, "網站資料夾裡還沒有「%s」（先跑過安裝），沒登記到首頁" % CONSOLE_DIR
    return raw, None


def projects_path(root):
    return os.path.join(root, CONSOLE_DIR, "projects.json")


def update_projects(root, fn):
    """寫 控制台\\projects.json 的唯一入口（12-06 總監：同時開案會丟資料）：拿著跨行程鎖讀、改、寫回，
    暫存檔名帶行程號與亂數、換檔遇佔用重試（做法同設定檔，見 console_config.update_json）。
    fn(目前清單) 回要存的清單或 None（不用寫）。讀不懂丟 ValueError、等不到鎖或換不了檔丟 ConfigBusy（OSError），都不動原檔。"""
    out = _cfg.update_json(projects_path(root), fn, empty=list)
    _ensure_labels(root)
    return out


def _ensure_labels(root):
    """專案代號對照表 控制台\\project_labels.json：沒有就補一份空的（新站頁面讀它才不會 404）。已經有的一律不動；補不成不影響登記。"""
    try:
        with open(os.path.join(root, CONSOLE_DIR, "project_labels.json"), "x", encoding="utf-8", newline="\n") as f:
            f.write("{}\n")
    except OSError:   # 含已經存在（FileExistsError）
        pass


BUSY_MSG = "首頁專案清單正被別的程式寫入，請稍後再試"


def register(name, root=None, dry=False, extra=None, skeleton_too=True):
    """把 name 登記到首頁。回 {"ok", "name", "msg"}；已經在首頁也算 ok。
    root 沒給時照設定檔找（精靈用）；給了就用它（套模板用，見 given_root）。dry＝只檢查不寫。
    skeleton_too=False：只登記、不建骨架（套模板用：骨架已經照「只建沒有的」建好）。
    extra：新登記那筆多帶的欄位（套模板帶 code＝代號，之後撞代號檢查用）；name、path、color 不會被蓋掉。"""
    err = check_name(name)
    if err:
        return {"ok": False, "name": name, "msg": err}
    root, err = given_root(root) if root else site_root()
    if err:
        return {"ok": False, "name": name, "msg": err}
    st = {}

    def look(projects):
        st["match"] = find_registered(root, name, projects)   # 大小寫、全形半形、正規化不同但是同一個專案，也算已登記
        return None

    def add(projects):
        look(projects)   # 鎖內再查一次：別人可能剛登記了同一個
        if st["match"] is not None:
            return None
        projects.append(dict(extra or {}, name=name, path=name, color=COLORS[len(projects) % len(COLORS)]))
        st["added"] = True
        return projects

    def conflict():
        m = st.get("match")
        if m is not None and m.get("path") != name:
            return {"ok": False, "name": name, "msg": "首頁已經有「%s」，跟「%s」是同一個專案，沒有再登記" % (m.get("path") or m.get("name"), name)}
        return None

    try:
        try:   # 先看一次（不拿鎖、不建任何檔：試跑與撞名時一個檔都不寫）；真的要加時鎖內再查一次
            look(_cfg._read_json_retry(projects_path(root), 1.0, kind=list))
        except FileNotFoundError:
            look([])
        if conflict():
            return conflict()
        if dry:
            return {"ok": True, "name": name, "msg": ("首頁已經有「%s」" if st["match"] is not None else "會加到首頁：%s") % name}
        if skeleton_too:
            skeleton(root, name)
        update_projects(root, add)
    except ValueError as e:
        return {"ok": False, "name": name, "msg": "首頁專案清單讀不懂（%s），沒有改它" % e}
    except OSError as e:
        busy = any(c.__name__ == "ConfigBusy" for c in type(e).__mro__)
        return {"ok": False, "name": name, "msg": (BUSY_MSG + "（這次沒有登記到首頁）") if busy else "首頁專案清單寫不進去（%s），這次沒有登記到首頁" % type(e).__name__}
    if conflict():
        return conflict()
    if not st.get("added"):
        return {"ok": True, "name": name, "msg": "首頁已經有「%s」" % name}
    return {"ok": True, "name": name, "msg": "已加到首頁：%s（重新整理首頁就看得到）" % name}


def name_for(folder):
    """專案資料夾 → 首頁專案名（資料夾最後一層的名字）。"""
    return os.path.basename(os.path.normpath(str(folder or "")))
