# -*- coding: utf-8 -*-
"""試玩檔怎麼送（試玩要效能最高、不要卡）。只決定兩件事：瀏覽器能留多久、大檔要不要先壓。
只管網址裡有 /試玩/ 的檔；能不能看照舊由 files_web_server 和 quote_gate 判斷，這裡不碰。

留多久：
- 檔名是「內容指紋」的（打包工具 Vite 放在 assets/ 的 名字-8碼.副檔名）：內容變了檔名一定變，留一年、不用再問。
- 其他的（index.html、Godot 的 pck／wasm、沒有指紋的模型）：每次問一句「有沒有變」，沒變回 304 不重送。
  有沒有變看內容（tag），不看修改時間：換上日期比較舊的檔，看時間會以為沒變，他就一直玩到舊版。
  Godot 檔名裡的 8 碼是提交編號，不是內容指紋，同一個提交重新匯出會同名不同內容，所以不能當成永遠不變。
- 一律 private：只留在看的人的瀏覽器，中間的 Cloudflare 不留（試玩內容只給登入的人看）。

先壓：wasm 39 MB 壓成 8 MB。pck 裡面多半是已經壓過的圖和聲音，再壓只少一成，不壓。壓好的放記憶體，內容沒變只壓一次。"""
import gzip
import hashlib
import os
import re
import threading
from urllib.parse import unquote, urlsplit

try:
    import brotli
except ImportError:
    brotli = None

_PLAY = "/試玩/"
_HASHED = re.compile(r"/assets/[^/]*-([A-Za-z0-9_-]{8})\.[A-Za-z0-9]+$")
WASM_MAX = 128 * 1024 * 1024
KEEP = 6
_done = {}
_lock = threading.Lock()


def is_play(url_path):
    return _PLAY in unquote(urlsplit(url_path).path)


def cache_control(url_path):
    """這個網址該帶的 Cache-Control；不是試玩檔回 None（照原本的規則）。"""
    path = unquote(urlsplit(url_path).path)
    if _PLAY not in path:
        return None
    m = _HASHED.search(path)
    if m and re.search(r"[A-Z0-9]", m.group(1)):   # 全小寫的可能只是一般單字（m-headless.glb），不當指紋
        return "private, max-age=31536000, immutable"
    return "private, no-cache"


def tag(url_path, f):
    """這個開著的檔的內容指紋（sha256）；不是試玩檔、檔名自己就是指紋、或算到一半被改寫，回空字串。把手一定退回開頭。
    每次都重算，不拿時間當「沒變」的憑據：169 MB 約 0.2 秒。"""
    if "immutable" in (cache_control(url_path) or "immutable"):
        return ""
    h, a = hashlib.sha256(), os.fstat(f.fileno())
    f.seek(0)
    while True:
        b = f.read(1 << 20)
        if not b:
            break
        h.update(b)
    f.seek(0)
    z = os.fstat(f.fileno())
    return h.hexdigest() if (a.st_size, a.st_mtime_ns) == (z.st_size, z.st_mtime_ns) else ""


def same(header, t):
    """If-None-Match 裡有沒有這個指紋。"""
    return bool(t) and any(x.strip().removeprefix("W/").strip('"') == t for x in (header or "").split(","))


def pick(accept):
    """瀏覽器收什麼壓縮：br 優先，沒有就 gzip，都不收回空字串。"""
    ok = set()
    for part in (accept or "").split(","):
        name, _, q = part.strip().partition(";")
        if q.replace(" ", "") not in ("q=0", "q=0.0", "q=0.00", "q=0.000"):
            ok.add(name.strip().lower())
    return "br" if brotli and "br" in ok else "gzip" if "gzip" in ok else ""


def squeeze(url_path, size, f, accept, has_range):
    """回 (編碼, 內容) 或 None（照原樣送）。f 是閘門開好的那個把手；回 None 時把手一定退回開頭。"""
    path = unquote(urlsplit(url_path).path)
    if _PLAY not in path or not path.lower().endswith(".wasm") or has_range or size > WASM_MAX:
        return None
    enc = pick(accept)
    if not enc:
        return None
    raw = f.read()
    if len(raw) != size:   # 正在被改寫：不壓，從頭照原樣送
        f.seek(0)
        return None
    key = (hashlib.sha256(raw).digest(), enc)
    with _lock:   # 鎖著壓：同時兩個人開也只壓一次
        got = _done.pop(key, None)
        if got is None:
            got = brotli.compress(raw, quality=5) if enc == "br" else gzip.compress(raw, 6)
        _done[key] = got
        while len(_done) > KEEP:
            _done.pop(next(iter(_done)))
    return enc, got
