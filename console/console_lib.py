"""Shared helpers for the project-console tools (standard library only).

Data lives in <remote root>/<project>/控制台/data/ and is written by both the web server
(files_web_server.py, /__console/ API) and these tools, so every write takes the same
cross-process lock file (data/.lock): appends are one write under the lock, JSON files are
replaced atomically (tmp + os.replace, retried while a reader holds the target).
"""
import json
import os
import sys as _sys
_sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from site_paths import safe_real  # 12-03：搬到工作室資料夾的專案仍算在網站根目錄內
_sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import console_config as _cfg  # 12-04 C3：這台電腦的設定，沒有設定檔時一律照舊
import sys
import time
from datetime import datetime

CONSOLE_DIR = "控制台"
LEAD_NAME = "主企劃"


def remote_root():
    """The folder the web server serves: CONSOLE_ROOT env > console_config.json paths.site_root > ~/Downloads/遠端下載.
    12-07：paths.site_root 寫了但不能用（不存在、相對路徑、磁碟根、跟金鑰資料夾重疊）時丟 console_config.SiteRootError，停下說原因。"""
    return os.environ.get("CONSOLE_ROOT") or _cfg.site_root(os.path.join(os.path.expanduser("~"), "Downloads", "遠端下載"))


PROJECTS_READ_RETRY = 1.0   # 秒：projects.json 剛好在換檔（被佔用、讀到一半）時重試多久


def read_projects(root=None):
    """網站根目錄 控制台\\projects.json 的原始清單（每一筆原樣）。讀 projects.json 一律走這裡（12-06 總監）：
    寫入那一方（site_project.update_projects）換檔的瞬間會讀失敗，這裡在 PROJECTS_READ_RETRY 秒內重試；
    檔案不在、一直讀不懂或不是清單回 []。"""
    path = os.path.join(root or remote_root(), CONSOLE_DIR, "projects.json")
    end = time.monotonic() + PROJECTS_READ_RETRY
    while True:
        try:
            with open(path, encoding="utf-8-sig") as f:
                lst = json.load(f)
            return lst if isinstance(lst, list) else []
        except FileNotFoundError:
            return []
        except (OSError, ValueError):
            if time.monotonic() > end:
                return []
        time.sleep(0.02)


def site_projects():
    """網站根目錄 控制台\\projects.json 的專案清單（讀不到或格式不對回 []）。"""
    return [p for p in read_projects() if isinstance(p, dict) and isinstance(p.get("path"), str) and p["path"]]


def is_archived(project, root=None):
    """這一頁收進封存了沒：自己那一筆有 archived，或它的父專案有（12-30：封存後提醒程式不再吵）。"""
    k = str(project).replace("\\", "/").strip("/")
    rows = {p["path"]: p for p in read_projects(root) if isinstance(p, dict) and isinstance(p.get("path"), str)}
    p = rows.get(k) or {}
    return bool(p.get("archived") or (rows.get(p.get("parent")) or {}).get("archived"))


def display_names():
    """{path: 顯示名}。12-05 總監裁決：專案顯示名只有一個來源＝projects.json 的 name（home_config、project.json 的 name 不再拿來顯示）。
    鍵值一律是 path；name 空的就顯示 path。"""
    return {p["path"]: (p.get("name") if isinstance(p.get("name"), str) and p["name"].strip() else p["path"]) for p in site_projects()}


def project_dir(project):
    project = project.replace("\\", "/").strip("/")
    p = safe_real(os.path.join(remote_root(), *project.split("/")), remote_root())
    root = os.path.realpath(remote_root())
    if not project or os.path.commonpath([p, root]) != root or p == root:
        sys.exit("專案名稱不對：%s" % project)
    if not os.path.isdir(p):
        sys.exit("找不到專案遠端資料夾：%s" % p)
    return p


def data_dir(project, create=False):
    d = os.path.join(project_dir(project), CONSOLE_DIR, "data")
    if create:
        os.makedirs(os.path.join(d, "items"), exist_ok=True)
    elif not os.path.isdir(d):
        sys.exit("這個專案還沒有控制台，先執行：python console_init.py %s" % project)
    return d


def list_items(project, status="open"):
    """某專案 控制台\\data\\items 裡的項目（照檔名排序）；status 給 None＝全部，預設只列本人還沒回的（open）。
    讀不到或不是 JSON 的檔略過。專案不存在或沒有控制台時丟 ValueError（不結束程式：模組在伺服器裡呼叫時 SystemExit
    會穿過一般的 except Exception；功能格 C 12-04 提醒）。12-04 總監：從 console_show --list 抽出來給各格共用。"""
    try:
        d = data_dir(project.replace("\\", "/").strip("/"))
    except SystemExit as e:
        raise ValueError(str(e.code))
    idir = os.path.join(d, "items")
    rows = []
    for fn in sorted(os.listdir(idir)) if os.path.isdir(idir) else []:
        if not fn.endswith(".json"):
            continue
        try:
            with open(os.path.join(idir, fn), encoding="utf-8") as f:
                it = json.load(f)
        except (OSError, ValueError):
            continue
        if status is None or it.get("status") == status:
            rows.append(it)
    return rows


def now_ts():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def new_id(prefix):
    return "%s%s_%03d" % (prefix, datetime.now().strftime("%Y%m%d_%H%M%S"), int(time.time() * 1000) % 1000)


class DataLock:
    """Same lock the server takes: one byte of <data>/.lock, retried for up to `timeout` seconds."""

    def __init__(self, data, timeout=10.0):
        self.path, self.timeout, self.f = os.path.join(data, ".lock"), timeout, None

    def __enter__(self):
        self.f = open(self.path, "a+b")
        end = time.monotonic() + self.timeout
        while True:
            try:
                self._lock(True)
                return self
            except OSError:
                if time.monotonic() > end:
                    self.f.close()
                    raise OSError("控制台資料忙碌中，鎖不到 %s" % self.path)
                time.sleep(0.03)

    def __exit__(self, *exc):
        try:
            self._lock(False)
        except OSError:
            pass
        self.f.close()

    def _lock(self, on):
        if os.name == "nt":
            import msvcrt
            self.f.seek(0)
            msvcrt.locking(self.f.fileno(), msvcrt.LK_NBLCK if on else msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(self.f.fileno(), (fcntl.LOCK_EX | fcntl.LOCK_NB) if on else fcntl.LOCK_UN)


def append_line(data, name, rec):
    """Append one JSON line to data/<name> (call inside DataLock)."""
    with open(os.path.join(data, name), "ab") as f:
        f.write((json.dumps(rec, ensure_ascii=False) + "\n").encode("utf-8"))
        f.flush()
        os.fsync(f.fileno())


def write_json(path, obj):
    """Atomic replace (call inside DataLock)."""
    tmp = "%s.%d.tmp" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.flush()
        os.fsync(f.fileno())
    for i in range(40):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if i == 39:
                os.remove(tmp)
                raise
            time.sleep(0.05)


def lead_name(project):
    """這個專案的對話與待處理項目上，企劃這一方顯示的名字：projects.json 有 "lead" 就用它（例：總監/甲案 = 甲案格），沒有就是「主企劃」。12-04"""
    for p in read_projects():
        if isinstance(p, dict) and p.get("path") == project.replace("\\", "/").strip("/") and isinstance(p.get("lead"), str) and p["lead"].strip():
            return p["lead"].strip()
    return LEAD_NAME


def collab_of(project):
    """這個專案是一個人做（solo，預設）還是多人協作（team）：projects.json 的 "collab"。12-04 本人 15:41：兩種的試玩回饋交辦流程不同。"""
    for p in read_projects():
        if isinstance(p, dict) and p.get("path") == project.replace("\\", "/").strip("/"):
            return "team" if p.get("collab") == "team" else "solo"
    return "solo"


# ---- 12-22 對話欄上下兩窗（console_split.py 開的）：誰送的卡，存在誰那一窗的資料夾，本人按完就回到那一窗 ----
def split_entry(project):
    """project 是某專案的第二窗（projects.json 的 split 子項）就回那一筆，不是回 None。"""
    k = str(project).replace("\\", "/").strip("/")
    return next((p for p in read_projects() if isinstance(p, dict) and "split" in p and p.get("path") == k and isinstance(p.get("parent"), str)), None)


def split_windows(data, on_only=False):
    """這個 data 資料夾的專案有哪些第二窗：[(那一筆, 它的 data 資料夾)]。沒開過的專案是 []。"""
    home, out = os.path.normcase(os.path.realpath(os.path.dirname(os.path.dirname(data)))), []
    for p in read_projects():
        if not isinstance(p, dict) or "split" not in p or not isinstance(p.get("path"), str) or (on_only and p.get("split") is not True):
            continue
        try:
            d = data_dir(p["path"])
        except SystemExit:
            continue
        if os.path.normcase(os.path.realpath(os.path.join(d, "..", "..", ".."))) == home:
            out.append((p, d))
    return out


def item_data(data, iid):
    """這張卡存在哪個 data 資料夾：先看專案自己的，再看它的第二窗；都沒有回 None。"""
    name = os.path.basename(str(iid)) + ".json"
    return next((d for d in [data] + [d for _, d in split_windows(data)] if os.path.isfile(os.path.join(d, "items", name))), None)


def _roles():
    try:
        # 跟 console_task.ROLES 同一份（CONSOLE_ROLES 可指定別份，測試用）
        with open(os.environ.get("CONSOLE_ROLES") or os.path.join(os.path.expanduser("~"), "Tools", "herdr", "restore", "roles.json"), encoding="utf-8-sig") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def pane_now(pane, roles=None):
    """格號換過（roles.json 的 movedTo）就回現在的格號：搬過的格，環境變數裡還是舊的。"""
    roles, seen = _roles() if roles is None else roles, set()
    while isinstance(roles.get(pane), dict) and roles[pane].get("movedTo") and pane not in seen:
        seen.add(pane)
        pane = roles[pane]["movedTo"]
    return pane


def my_window(data):
    """現在跑這支程式的這一格，是不是這個專案第二窗的那一格：是就回 (那一筆, 它的 data)，不是回 None。
    只看格號（HERDR_PANE_ID），不看名字：對開窗時登記的 panes；沒登記格號的，對那一窗的監看寫的 alive.json。"""
    me = os.environ.get("HERDR_PANE_ID", "").strip()
    if not me:
        return None
    roles = _roles()
    me = pane_now(me, roles)
    for p, d in split_windows(data, on_only=True):
        panes = p.get("panes") if isinstance(p.get("panes"), list) and p.get("panes") else None
        if panes is None:
            try:
                with open(os.path.join(d, "alive.json"), encoding="utf-8") as f:
                    panes = [json.load(f).get("pane")]
            except (OSError, ValueError, AttributeError):
                panes = []
        if me in {pane_now(str(x), roles) for x in panes if x}:
            return p, d
    return None


def window_for(data, topic="", task=None):
    """系統自動寫進對話的一行，該寫進哪一窗（回 data 資料夾）；沒開第二窗、或不歸它管的，回原本的 data。
    topic：按鈕類（gen 產圖、review 審圖、asset 資產庫），看那一窗登記的 takes。
    task：一件工作，看負責的是哪一格：有格號只看格號；沒格號才看負責人寫的是不是那一格的稱呼。"""
    for p, d in split_windows(data, on_only=True):
        if topic:
            if topic in (p.get("takes") or []):
                return d
            continue
        t = task if isinstance(task, dict) else {}
        pane, owner = str(t.get("pane") or "").strip(), " ".join(str(t.get("owner") or "").split())
        if pane:
            roles = _roles()
            if pane_now(pane, roles) in {pane_now(str(x), roles) for x in p.get("panes") or []}:
                return d
        elif owner and (owner == p.get("name") or (p.get("lead") and str(p["lead"]) in owner)):
            return d
    return data


def append_window(data, rec, topic="", task=None):
    """把一行寫進該去的那一窗。呼叫端已拿著 data 的鎖；寫別窗時另外拿那一窗的（順序一律專案自己的先）。回寫進哪個資料夾。"""
    d = window_for(data, topic, task)
    if d == data:
        append_line(data, "chat.jsonl", rec)
    else:
        with DataLock(d):
            append_line(d, "chat.jsonl", rec)
    return d


def reject_local_path(url, what):
    """文件網址寫成本機路徑（C:/…、反斜線開頭）就停下來說明。Git Bash 會把斜線開頭的參數改成 C:/Program Files/Git/…，本人點了會 404。12-04"""
    import re
    u = str(url or "").strip()
    if re.match(r"^[A-Za-z]:[\\/]", u) or u.startswith("\\"):
        sys.exit("%s 看起來是本機路徑：%s\n請寫相對於專案遠端資料夾的網址，例如 文件/xxx.html。"
                 "在 Git Bash 送的話，斜線開頭的參數會被改成 Windows 路徑，請在指令前加 MSYS_NO_PATHCONV=1，或直接寫不帶斜線的相對網址。" % (what, u))


def lead_line(text, kind="chat", item=None, name=LEAD_NAME):
    rec = {"id": new_id("l"), "at": now_ts(), "from": "lead", "who": name, "kind": kind, "text": text}
    if item:
        rec["item"] = item
    return rec


def utf8_stdout():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


# ---------- images (v4) ----------
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp", ".gif")


def site_path(abs_path):
    """Site-absolute URL path (not percent-encoded) of a file inside the remote root, else None."""
    root = os.path.realpath(remote_root())
    real = safe_real(abs_path, remote_root())
    try:
        if os.path.commonpath([real, root]) != root:
            return None
    except ValueError:
        return None
    return "/" + os.path.relpath(real, root).replace(os.sep, "/")


def local_path(url):
    """The file behind a site-absolute URL path, or None."""
    if not isinstance(url, str) or not url.startswith("/"):
        return None
    p = safe_real(os.path.join(remote_root(), *url.split("?")[0].strip("/").split("/")), remote_root())
    return p if os.path.isfile(p) else None


def safe_stem(name, limit=60):
    import re
    return re.sub(r"[^\w\-]+", "_", os.path.splitext(os.path.basename(name))[0])[:limit].strip("_") or "img"


def image_size(path):
    """(width, height) of a png / jpg / gif / webp, or (0, 0). Pillow when installed, else the file header."""
    try:
        from PIL import Image
        with Image.open(path) as im:
            return im.size
    except Exception:
        pass
    import struct
    try:
        with open(path, "rb") as f:
            h = f.read(32)
            if h[:8] == b"\x89PNG\r\n\x1a\n":
                return struct.unpack(">II", h[16:24])
            if h[:6] in (b"GIF87a", b"GIF89a"):
                return struct.unpack("<HH", h[6:10])
            if h[:4] == b"RIFF" and h[8:12] == b"WEBP":
                if h[12:16] == b"VP8X":
                    return (int.from_bytes(h[24:27], "little") + 1, int.from_bytes(h[27:30], "little") + 1)
                if h[12:16] == b"VP8 ":
                    w, hh = struct.unpack("<HH", h[26:30])
                    return (w & 0x3FFF, hh & 0x3FFF)
                if h[12:16] == b"VP8L":
                    b = int.from_bytes(h[21:25], "little")
                    return ((b & 0x3FFF) + 1, ((b >> 14) & 0x3FFF) + 1)
            if h[:2] == b"\xff\xd8":
                f.seek(2)
                while True:
                    b = f.read(4)
                    if len(b) < 4 or b[0] != 0xFF:
                        break
                    n = struct.unpack(">H", b[2:4])[0]
                    if b[1] in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                        hh, w = struct.unpack(">HH", f.read(5)[1:5])
                        return (w, hh)
                    f.seek(n - 2, 1)
    except (OSError, struct.error):
        pass
    return (0, 0)


def make_thumb(src, dst_stem, size=420):
    """Write a thumbnail next to dst_stem (+ .webp, or .png without webp support). Returns the file path,
    or None when Pillow is missing / the image cannot be read (the page then shows the original)."""
    try:
        from PIL import Image, features
    except Exception:
        return None
    try:
        with Image.open(src) as im:
            im.seek(0)
            pixel = max(im.size) <= 256  # small pixel art: scale up sharply instead of blurring
            if im.mode not in ("RGB", "RGBA"):
                im = im.convert("RGBA")
            if pixel:
                k = max(1, size // max(im.size))
                im = im.resize((im.size[0] * k, im.size[1] * k), Image.NEAREST)
            else:
                im.thumbnail((size, size), Image.LANCZOS)
            ext = ".webp" if features.check("webp") else ".png"
            os.makedirs(os.path.dirname(dst_stem), exist_ok=True)
            out = dst_stem + ext
            if ext == ".webp":
                im.save(out, "WEBP", quality=82, lossless=pixel)
            else:
                im.save(out, "PNG", optimize=True)
            return out
    except Exception:
        return None


# ---------- asset category order (v6) ----------
# 美術資產分類照「一個遊戲在美術上的優先順序」排，不照筆畫；專案沒有 data\asset_categories.json 時用這份。
DEFAULT_CATS = [("角色", ["立繪", "Q版小人", "表情與差分"]), ("主視覺", ["標題圖", "宣傳圖", "商店圖"]), ("介面", ["框與面板", "按鈕", "圖示", "小元件", "字體"]),
                ("怪物", []), ("寵物與夥伴", []), ("場景", ["地板", "背景", "場外"]), ("特效", []), ("道具與裝備圖示", []), ("規範", ["色票", "字體", "說明"]), ("其他", [])]
_ZH_NUM = {c: "%02d" % (i + 1) for i, c in enumerate("一二三四五六七八九十")}


def zh_key(name):
    """Sort key that keeps 第三區 < 第四區 < 第五區 (plain code-point order would not)."""
    return "".join(_ZH_NUM.get(c, c) for c in name)


def load_cat_order(data):
    """[(top, [children…])…] of a project (its asset_categories.json, else the default)."""
    try:
        with open(os.path.join(data, "asset_categories.json"), encoding="utf-8") as f:
            d = json.load(f)
        order = d.get("order") if isinstance(d, dict) else d
        out = [(str(c["name"]), [str(k) for k in (c.get("children") or [])]) for c in order if isinstance(c, dict) and c.get("name")]
        if out:
            return out
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return [(n, list(k)) for n, k in DEFAULT_CATS]


def unlisted_cats(data, cats):
    """Category paths (1st / 2nd level) used by assets but missing from the order."""
    order = dict(load_cat_order(data))
    miss = []
    for c in cats:
        parts = [p for p in str(c or "").replace("／", "/").split("/") if p]
        if not parts:
            continue
        if parts[0] not in order:
            miss.append(parts[0])
        elif len(parts) > 1 and order[parts[0]] and parts[1] not in order[parts[0]]:  # 第二層只在該大類有排過順序時才提醒
            miss.append(parts[0] + "/" + parts[1])
    return sorted(set(miss), key=zh_key)
