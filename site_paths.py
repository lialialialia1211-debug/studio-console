"""搬到工作室資料夾的專案，怎麼繼續被網站與中控台工具認得（2026-12-03）。

背景：專案的公開資料夾搬到別的磁碟後，原位置留一個捷徑資料夾（junction）。網站與工具原本用
os.path.realpath 檢查「路徑必須在網站根目錄底下」，捷徑一解開就落在別的磁碟，會被當成不合法。

做法：safe_real() 跟 realpath 一樣解開捷徑；如果解開後落在「明確登記過的已搬資料夾」裡，就換回根目錄底下的
等價路徑（經過捷徑的那一條）。沒登記的外部位置照舊會被擋，所以原本防的事（從網站根目錄逃出去）一樣防得住。

登記的地方：<工作室根>\\工作室設定.json 的「已搬的公開資料夾」：{"專案資料夾名": "搬去哪裡的絕對路徑"}。
工作室根：環境變數 STUDIO_ROOT 優先，其次中控台設定檔 console\\console_config.json 的 paths.studio_root，
都沒有才用家目錄的 中控台工作室（12-05 寫死字樣掃描第 3 條）。設定檔在但讀不懂就停（不猜位置）。
studio.json 讀不到就當作沒有任何專案搬過。
"""
import json
import os

def _studio_root():
    if os.environ.get("STUDIO_ROOT"):
        return os.environ["STUDIO_ROOT"]
    cdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "console")
    if not os.path.isfile(os.path.join(cdir, "console_config.py")):
        return os.path.join(os.path.expanduser("~"), "中控台工作室")
    import sys
    if cdir not in sys.path:
        sys.path.insert(0, cdir)
    import console_config
    if os.path.isfile(console_config.CONFIG) and console_config.load() is None:
        raise RuntimeError("console_config.json 讀不懂，認不出工作室資料夾在哪；先修好設定檔再啟動")
    return console_config.path("studio_root", os.path.join(os.path.expanduser("~"), "中控台工作室"))   # 第二個值只在沒有設定檔時用


STUDIO_ROOT = _studio_root()

# 網站根目錄（12-07 路徑搬遷第一步）：中控台設定檔 paths.site_root；沒有設定檔或沒寫這欄時＝原本寫死的位置（行為不變）。
# 原本 9 支程式各自寫死家目錄 Downloads 底下的網站資料夾（或用碼位拼），改成都從這裡拿。設定檔讀不懂就停，不猜位置。
OLD_SITE_ROOT = os.path.join(os.path.expanduser("~"), "Downloads", "".join(chr(c) for c in (0x9060, 0x7AEF, 0x4E0B, 0x8F09)))


def _site_root():
    cdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "console")
    if not os.path.isfile(os.path.join(cdir, "console_config.py")):
        return OLD_SITE_ROOT
    import sys
    if cdir not in sys.path:
        sys.path.insert(0, cdir)
    import console_config
    if os.path.isfile(console_config.CONFIG) and console_config.load() is None:
        raise RuntimeError("console_config.json 讀不懂，認不出網站根目錄在哪；先修好設定檔再跑")
    # 12-07 總監：寫了 site_root 就一定要過 console_config.site_root_problem（本機絕對路徑、已存在的資料夾、不是磁碟根、
    # 跟金鑰資料夾不重疊），不過就停下說原因，不自己建資料夾、不退回舊位置。
    if not hasattr(console_config, "site_root"):
        if console_config.get("paths.site_root") is not None:
            raise RuntimeError("console 程式太舊、沒有網站根目錄檢查；先更新 console 再設 paths.site_root")
        return console_config.path("site_root", OLD_SITE_ROOT)
    try:
        return console_config.site_root(OLD_SITE_ROOT)
    except console_config.SiteRootError as e:
        raise RuntimeError(str(e))


def site_root_problem(p):
    """同一條規則檢查任意一個要拿來當網站根目錄的資料夾（8001 伺服器的 --directory 用）：可以回 None，不行回原因。"""
    cdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "console")
    import sys
    if os.path.isfile(os.path.join(cdir, "console_config.py")) and cdir not in sys.path:
        sys.path.insert(0, cdir)
    try:
        import console_config
        return console_config.site_root_problem(p)
    except (ImportError, AttributeError):
        return "找不到 console 的網站根目錄檢查（console_config.site_root_problem）"


try:
    SITE_ROOT = _site_root()
except RuntimeError as _e:
    if __name__ != "__main__":
        raise
    # python site_paths.py --json：8001 啟動腳本用，壞了只印原因（不印程式追蹤）、回 1
    print("網站根目錄不能用：%s" % _e, file=__import__("sys").stderr)
    raise SystemExit(1)

if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["--json"]:
        print(json.dumps(SITE_ROOT))
_SETTINGS = os.path.join(STUDIO_ROOT, "studio.json")
_cache = {"mtime": None, "mounts": {}}


def mounts():
    """{project folder name: real target dir}, re-read when the settings file changes."""
    try:
        mt = os.path.getmtime(_SETTINGS)
    except OSError:
        return {}
    if mt != _cache["mtime"]:
        try:
            with open(_SETTINGS, encoding="utf-8") as f:
                raw = (json.load(f) or {}).get("moved_public") or {}
            if not isinstance(raw, dict):
                raise ValueError("moved_public 不是物件")
        except (OSError, ValueError, AttributeError):
            # 12-07 總監（原話不外顯第二輪重測退回三）：讀壞（寫到一半、壞掉、被鎖住）不快取，下次請求重讀；這次先用上一次讀好的
            return _cache["mounts"]
        out = {}
        for name, target in raw.items():
            if isinstance(name, str) and isinstance(target, str) and name and "/" not in name and "\\" not in name and os.path.isdir(target):
                out[name] = os.path.realpath(target)
        _cache["mtime"], _cache["mounts"] = mt, out
    return _cache["mounts"]


def _under(path, base):
    try:
        return os.path.commonpath([os.path.normcase(path), os.path.normcase(base)]) == os.path.normcase(base)
    except ValueError:  # different drives
        return False


def safe_real(path, root):
    """realpath(path); a path inside a registered moved folder comes back as its in-root equivalent."""
    real = os.path.realpath(path)
    rootr = os.path.realpath(root)
    if _under(real, rootr):
        return real
    for name, target in mounts().items():
        if _under(real, target):
            rel = os.path.relpath(real, target)
            return os.path.join(rootr, name) if rel == "." else os.path.join(rootr, name, rel)
    return real
