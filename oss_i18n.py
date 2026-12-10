r"""黑底視窗（install.py、start.py）的中英雙語（12-10 OSS，程式格二）。字典跟網頁同一份：console\jobs\i18n_en.json。

語言：console\console_config.json 的 ui.lang（在網頁「設定 → Language」選了就會寫進去）；沒有就看 Windows 的顯示語言，
不是中文一律英文。中文時什麼都不做（輸出與原本一字不差）。
用法（install.py、start.py 開頭）：
    import oss_i18n; print = oss_i18n.wrap(print); T = oss_i18n.tr
翻法同網頁：整句 → 數字換成 {#} 再查 → 樣板 {0}{1} → 逐段換（全部換得掉才用）；路徑與網址不翻、原樣保留。
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
CJK = re.compile(r"[㐀-鿿豈-﫿]")
NUM = re.compile(r"\d+(?:[.,]\d+)*")
# 路徑與網址：真的資料夾名（例如 資料\網站）不能翻成英文，不然照著找會找不到
OPAQUE = re.compile(r"(?:[A-Za-z]:\\|\\\\|https?://|~\\)[^\s，。；、（）「」]*|[\w.-]*[\\/][^\s，。；、（）「」]+")


def _sys_lang():
    try:
        import ctypes
        lid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        return "zh" if (lid & 0x3FF) == 0x04 else "en"   # 0x04 = 中文（繁、簡都算）
    except Exception:  # noqa: BLE001
        import locale
        loc = (locale.getlocale()[0] or "").lower()
        return "zh" if loc.startswith(("zh", "chinese")) else "en"


def lang():
    try:
        with open(os.path.join(HERE, "console", "console_config.json"), encoding="utf-8-sig") as f:
            v = ((json.load(f) or {}).get("ui") or {}).get("lang")
        if v in ("zh", "en"):
            return v
    except (OSError, ValueError, AttributeError):
        pass
    return _sys_lang()


LANG = os.environ.get("CONSOLE_LANG") if os.environ.get("CONSOLE_LANG") in ("zh", "en") else lang()
_D, _P, _FR = {}, [], None
if LANG == "en":
    try:
        with open(os.path.join(HERE, "console", "jobs", "i18n_en.json"), encoding="utf-8") as f:
            _j = json.load(f)
        _D = _j.get("exact") or {}
        for k, v in (_j.get("patterns") or {}).items():
            rx = re.escape(k)
            rx = re.sub(r"\\\{(\d+)\\\}", r"(.+?)", rx)
            _P.append((re.compile("^" + rx + "$"), v))
        _keys = sorted((k for k in _D if CJK.search(k) and "{#}" not in k and _D[k]), key=len, reverse=True)
        _FR = re.compile("|".join(re.escape(k) for k in _keys)) if _keys else None
    except (OSError, ValueError):
        LANG = "zh"


def _part(x):
    y = tr(x)
    return ", ".join(tr(p) for p in x.split("、")) if y == x and "、" in x else y


def tr(s):
    if LANG != "en" or not isinstance(s, str) or not CJK.search(s):
        return s
    if "\n" in s:
        return "\n".join(tr(x) for x in s.split("\n"))
    m = re.match(r"^(\s*)(.*?)(\s*)$", s, re.S)
    lead, core, tail = m.group(1), m.group(2), m.group(3)
    if core in _D:
        return lead + _D[core] + tail
    nums = []
    norm = NUM.sub(lambda g: nums.append(g.group(0)) or "{#}", core)
    if nums and norm in _D:
        it = iter(nums)
        return lead + re.sub(r"\{#\}", lambda _: next(it, ""), _D[norm]) + tail
    for rx, en in _P:
        g = rx.match(core)
        if g:
            return lead + re.sub(r"\{(\d+)\}", lambda k: _part(g.group(int(k.group(1)) + 1)), en) + tail
    if _FR is not None:
        keep = []
        masked = OPAQUE.sub(lambda g: keep.append(g.group(0)) or "\x00%d\x00" % (len(keep) - 1), core)
        z = _FR.sub(lambda g: " " + _D[g.group(0)] + " ", masked)
        for a, b in (("（", " ("), ("）", ")"), ("，", ", "), ("：", ": "), ("；", "; "), ("。", ". "), ("、", ", "), ("「", '"'), ("」", '"')):
            z = z.replace(a, b)
        z = re.sub(r"[ \t]{2,}", " ", z)
        z = re.sub(r" +([,.:;)!?])", r"\1", z)
        z = re.sub(r"\( +", "(", z)
        if not CJK.search(z):
            z = re.sub(r"\x00(\d+)\x00", lambda g: keep[int(g.group(1))], z)
            return lead + re.sub(r" {2,}", " ", z).strip() + tail
    return s


def wrap(p):
    """把 print 包起來：英文模式時每個字串參數先翻。"""
    if LANG != "en":
        return p

    def _print(*a, **k):
        return p(*[tr(x) if isinstance(x, str) else x for x in a], **k)
    return _print
