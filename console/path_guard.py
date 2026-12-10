"""路徑防護共用函式（12-07 總監：解析真實路徑、拒絕 UNC／替代資料流／太大範圍、secrets 檢查，各處都用這一支，不各寫各的）。

用法：
    reason = path_guard.check(p, secrets_dirs=[...], deny_under=[...])
    if reason: 拒絕並把 reason 講給人看
白名單做法：只收「一般的本機磁碟路徑」（磁碟代號、冒號、斜線開頭，之後不能再有冒號），其他一律拒絕。
"""
import os
import re

SEP = chr(92)
LONG_PREFIX = SEP * 2 + "?" + SEP          # 長路徑前綴（兩個反斜線、問號、反斜線）
LONG_UNC = LONG_PREFIX + "UNC" + SEP
_PLAIN = re.compile(r"^[A-Za-z]:[\\/]")
_SUP = "\u00b9\u00b2\u00b3"   # 上標 1 2 3：Windows 也把 COM¹ 這種當裝置名
_RESERVED = ({"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"} | {"COM%d" % i for i in range(1, 10)} | {"LPT%d" % i for i in range(1, 10)}
             | {"COM" + c for c in _SUP} | {"LPT" + c for c in _SUP})


REALPATH_SEC = 5   # 解析太久（例：掛掉的網路磁碟）就當解析不了


def _realpath_timed(p):
    import threading
    out = []
    t = threading.Thread(target=lambda: out.append(os.path.realpath(p)), daemon=True)
    t.start()
    t.join(REALPATH_SEC)
    if not out:
        raise OSError("解析太久")
    return out[0]


def real(p):
    """解析 junction、符號連結、短檔名後的真實路徑（去掉長路徑前綴、大小寫統一），比對用。"""
    p = str(p)
    if p.startswith((LONG_PREFIX, "//?/")) and not p[4:].upper().startswith("UNC"):
        p = p[4:]
    try:
        r = _realpath_timed(p)
    except (OSError, ValueError):
        r = os.path.abspath(p)
    if r.startswith(LONG_PREFIX) and not r.startswith(LONG_UNC):
        r = r[4:]
    return os.path.normcase(r)


def plain_local(p):
    """是不是一般的本機磁碟路徑：C:\\ 或 C:/ 開頭、之後沒有冒號（替代資料流）、不是 UNC、不是裝置名稱。"""
    p = str(p)
    if not _PLAIN.match(p) or ":" in p[2:] or any(ord(c) < 32 for c in p):
        return False
    for part in re.split(r"[\\/]", p[3:]):
        if part.split(".", 1)[0].strip().upper() in _RESERVED:
            return False
    return True


def _drive_remote(p):
    """磁碟代號是不是對應到網路磁碟機（例：Z: 對應到 \\\\server\\share）。判斷不了當作是（擋）。"""
    try:
        import ctypes
        return ctypes.windll.kernel32.GetDriveTypeW(p[:2] + SEP) == 4   # DRIVE_REMOTE
    except Exception:  # noqa: BLE001
        return os.name == "nt"


def _is_under(rp, d):
    rd = real(d).rstrip(SEP)
    return rp == rd or rp.startswith(rd + SEP)


def too_wide(p):
    """真實路徑是磁碟根、使用者家目錄、或家目錄的上層：範圍太大。"""
    r, home = real(p), real(os.path.expanduser("~"))
    return os.path.dirname(r) == r or r == home or home.startswith(r.rstrip(SEP) + SEP)


def in_secrets(p, secrets_dirs=()):
    """真實路徑任何一層叫 secrets，或在給的金鑰資料夾底下。"""
    rp = real(p)
    if any(part.lower() == "secrets" for part in rp.split(SEP)):
        return True
    return any(d and _is_under(rp, d) for d in secrets_dirs)


def check(p, secrets_dirs=(), deny_under=(), wide_ok=False):
    """回拒絕理由（空字串＝可以用）。原本寫的路徑與解析後的真實路徑都要過：
    一般本機磁碟路徑、不是太大範圍（wide_ok 時不查）、不在 secrets、不在 deny_under 任一個底下。"""
    p = str(p)
    if not plain_local(p):
        return "不是一般的本機磁碟路徑（網路路徑、長路徑前綴、替代資料流、裝置名稱都不收）"
    if _drive_remote(p):
        return "在網路磁碟機上"
    rp = real(p)
    if rp.startswith(SEP * 2) or not plain_local(rp):
        return "解析後指到網路路徑或特殊位置"
    if not wide_ok and too_wide(p):
        return "範圍太大（磁碟根、家目錄或它的上層）"
    if in_secrets(p, secrets_dirs):
        return "在金鑰資料夾裡"
    for d in deny_under:
        if d and _is_under(rp, d):
            return "在不允許的資料夾裡"
    if hard_linked(p):
        return "這個檔有硬連結（同一份內容還有別的名字），不碰它"
    return ""


def hard_linked(p):
    """p 已存在、是檔、而且連結數大於 1（mklink /H 做的）。Windows 上 os.stat 的 st_nlink 取自 GetFileInformationByHandle，可靠。"""
    try:
        st = os.stat(p)
    except (OSError, ValueError):
        return False
    return os.path.isfile(p) and st.st_nlink > 1


def write_text(path, text, force=False, **kw):
    """安全寫檔：先過 check（kw 傳給它）；目標已存在預設拒絕（force=True 才覆蓋）；
    先寫同資料夾的暫存檔再 os.replace（換掉的是目錄項，不會寫穿硬連結到另一個檔）。不行就丟 ValueError（內容是理由）。"""
    why = check(path, **kw)
    if why:
        raise ValueError(why)
    if os.path.lexists(path):
        if not force:
            raise ValueError("目標已經存在；確定要覆蓋請加 --force")
        if not os.path.isfile(path) or os.path.islink(path):
            raise ValueError("目標不是一般的檔")
    d = os.path.dirname(os.path.abspath(path))
    import tempfile
    fd, tmp = tempfile.mkstemp(prefix=".tmp_", suffix=".part", dir=d)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)   # 自己剛建的暫存檔（寫一半），不是使用者的檔
        except OSError:
            pass
        raise


def expand(pattern, secrets_dirs=(), deny_under=()):
    """展開萬用字元，每一個結果都解析成真實路徑再過一次 check。回 (可以用的, [(被擋的, 理由)])。"""
    import glob
    ok, bad = [], []
    for x in sorted(glob.glob(pattern)) if any(c in pattern for c in "*?[") else [pattern]:
        why = check(x, secrets_dirs, deny_under)
        (bad.append((x, why)) if why else ok.append(x))
    return ok, bad
