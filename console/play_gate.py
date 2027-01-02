# -*- coding: utf-8 -*-
"""遊戲自己一個網址（12-24 總監定案；依據：資安複查_1224／第3題「要做的／伺服器」四條）。
為什麼：遊戲跟中控台同網址時，遊戲的程式能用本人的身分傳話、按核准、讀對話。換一個網址，瀏覽器就會擋。

設定（console_config.json 的 web；兩個都沒寫＝整支不作用，網站跟以前一樣）：
  files_origin   中控台的網址，例如 https://files.example.com。寫了就只認自己的網址名稱（第 5 條），並帶第 3 條的標頭
  play_origin    遊戲的網址，例如 https://play.example.com。要 files_origin 也寫對才作用
  play_redirect  true＝files 上的試玩轉到遊戲網址。預設關：要等網址開好、存檔搬過而且驗過才開。

五條：
1. 遊戲網址：只收 GET／HEAD，只給「已登記專案的 試玩\\<某一版>\\ 底下」的檔；其他（/__ 介面、專案別的資料夾、試玩最上層的回饋追蹤）一律 403，不列資料夾。
   判斷看檔案真正的位置（捷徑、大小寫、結尾點、短檔名都解開），不看網址長相。另外要求這個請求驗得過是本人。
2. 中控台網址：試玩的程式（網頁、js、wasm、svg…）轉到遊戲網址。json 與圖片影片不轉，中控台頁自己要讀，而且它們不會執行。
3. 中控台和審圖網址的回應帶 frame-ancestors 'self'：別的網址不能把它們框進去。
4. 遊戲網址的回應帶 frame-ancestors 'self' <中控台>、nosniff、Origin-Agent-Cluster。
5. 請求寫的網址名稱（Host）只收中控台、遊戲、審圖、127.0.0.1、localhost、[::1]，一字不差地比，其他一律 403。
   為什麼：後面每一關都靠網址名稱決定要不要擋，名字多一個點就認不得，整關會被跳過（12-24 架構格實測審圖那關）。

另外收 POST /__play/beat（{"game": "遊戲名", "on": true}）：中控台頁回報「正在玩」，寫進 play_state，畫圖和背景測試看到就先停。"""
import json
import os
import re
import secrets
import threading
import time
from urllib.parse import quote, unquote, urlsplit

import console_config as _cfg

PLAY = "試玩"
SAVE_PAGE = "/play_save_in.html"
BEAT = "/__play/beat"
KEEPER = "/play_sw.js"   # 把大包留在瀏覽器裡的那支（遊戲網址和中控台網址都要拿得到，放在最上層才管得到各案的試玩）
HERE = os.path.dirname(os.path.abspath(__file__))
STAY = {".json", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".avif", ".mp4", ".webm", ".mov", ".mp3", ".ogg", ".wav"}
SECRET_NAMES = {"回饋追蹤.json"}
_lock = threading.Lock()
_roots = {"at": -1e9, "dir": None, "list": ()}


def _origin(key):
    v = _cfg.get("web." + key)
    if not isinstance(v, str):
        return ""
    m = re.fullmatch(r"(https?://[a-z0-9.-]+(?::\d+)?)/?", v.strip().lower())
    return m.group(1) if m else ""


def conf():
    """(遊戲網址, 中控台網址, 要不要轉)。遊戲網址要中控台網址也寫對、而且不是同一個才作用。"""
    p, f = _origin("play_origin"), _origin("files_origin")
    if not f or not p or urlsplit(p).hostname == urlsplit(f).hostname:
        p = ""
    return p, f, bool(p) and _cfg.get("web.play_redirect") is True


def host_name(h):
    """請求寫的網址名稱（小寫、去掉埠號，其他一個字都不動）。沒有 Host 標頭回 None；寫了兩個或寫法不對回空字串。"""
    got = h.headers.get_all("Host") or []
    if not got:
        return None
    m = re.fullmatch(r"([a-z0-9._-]+|\[::1\])(?::\d{1,5})?", got[0].strip().lower())
    return m.group(1) if m and len(got) == 1 else ""


def host_ok(h):
    p, f, _ = conf()
    if not f:
        return True
    n = host_name(h)
    return n is None or n in {"127.0.0.1", "localhost", "[::1]", urlsplit(f).hostname, urlsplit(p).hostname if p else "localhost", h.art_host or "localhost"}


def side(h):
    """這個請求是哪一邊："play"、"files"、"art" 或 ""（本機、沒設定）。"""
    p, f, _ = conf()
    host = host_name(h) if f else ""
    if not host:
        return ""
    return "play" if p and host == urlsplit(p).hostname else "files" if host == urlsplit(f).hostname else "art" if h.art_host and host == h.art_host else ""


def _play_roots(directory):
    now = time.monotonic()
    with _lock:
        if _roots["dir"] == directory and now - _roots["at"] < 10:
            return _roots["list"]
    out = []
    try:
        with open(os.path.join(directory, "控制台", "projects.json"), encoding="utf-8-sig") as fh:
            names = [p.get("path") for p in json.load(fh) if isinstance(p, dict)]
    except (OSError, ValueError):
        names = []
    for n in names:
        if isinstance(n, str) and n and not re.search(r'[\\:*?"<>|]|(^|/)\.{1,2}(/|$)', n):
            base = os.path.join(directory, *n.strip("/").split("/"), PLAY)
            if os.path.isdir(base):
                out.append((os.path.normcase(os.path.realpath(base)), n.strip("/")))
    with _lock:
        _roots.update(at=now, dir=directory, list=tuple(out))
    return tuple(out)


def _inside(real, directory):
    """真實路徑在哪個專案的試玩底下：(專案, [底下各層])，不在回 None。"""
    c = os.path.normcase(real)
    for root, name in _play_roots(directory):
        if c == root:
            return name, []
        if c.startswith(root + os.sep):
            return name, real[len(root) + 1:].split(os.sep)
    return None


def find(h):
    raw = unquote(urlsplit(h.path).path)
    if re.search(r"[\x00-\x1f\\:]", raw):
        return None, ""
    real = os.path.realpath(h.translate_path(h.path))
    return _inside(real, h.directory), real


def _allowed(hit, real):
    if not hit or not hit[1] or hit[1][-1] in SECRET_NAMES:
        return False
    return len(hit[1]) >= 2 or os.path.isdir(real)   # 試玩最上層只有資料夾可以進，檔案（回饋追蹤等）不給


def _say(h, code, text):
    body = text.encode("utf-8")
    h.send_response(code)
    h.send_header("Content-Type", "text/plain; charset=utf-8")
    h.send_header("Content-Length", str(len(body)))
    h.end_headers()
    if h.command != "HEAD":
        h.wfile.write(body)
    h.close_connection = True   # POST 的內容沒有讀，這條連線不能再用


def _save_page(h, files):
    nonce = secrets.token_urlsafe(16)
    with open(os.path.join(HERE, "play_save_in.html"), encoding="utf-8") as fh:
        body = fh.read().replace("__NONCE__", nonce).replace("__FILES__", files).encode("utf-8")
    h._play_csp = "default-src 'none'; script-src 'nonce-%s'; frame-ancestors %s" % (nonce, files)
    h.send_response(200)
    h.send_header("Content-Type", "text/html; charset=utf-8")
    h.send_header("Content-Length", str(len(body)))
    h.end_headers()
    if h.command != "HEAD":
        h.wfile.write(body)


def beat(h):
    """中控台頁回報正在玩／不玩了。只收中控台自己的頁、本人登入的（跟其他按鈕同一套判斷）。"""
    if not h._same_origin():
        h.close_connection = True
        return h._json(403, {"error": "只收中控台自己的頁"})
    if h._console_auth() is None:
        h.close_connection = True
        return None
    d = h._read_json_body(2000)
    if d is None:
        return None
    if not isinstance(d, dict) or not isinstance(d.get("on"), bool) or not isinstance(d.get("game", ""), str):
        return h._json(400, {"error": "要 game（遊戲名）和 on（true／false）"})
    try:
        import play_state   # 這台電腦自己的工具，放在伺服器旁邊；別台沒有就不記
    except ImportError:
        return h._json(200, {"ok": False, "playing": ""})
    try:
        play_state.mark(d.get("game") or "遊戲", d["on"])
        return h._json(200, {"ok": True, "playing": play_state.playing()})
    except OSError:
        return h._json(200, {"ok": False, "playing": ""})


def _keeper(h):
    with open(os.path.join(HERE, "play_sw.js"), "rb") as fh:
        body = fh.read()
    h.send_response(200)
    h.send_header("Content-Type", "text/javascript; charset=utf-8")
    h.send_header("Cache-Control", "private, no-cache")
    h.send_header("Content-Length", str(len(body)))
    h.end_headers()
    if h.command != "HEAD":
        h.wfile.write(body)


def gate(h):
    """每個請求最先問這裡。True＝已經回應完，後面的介面都不要再跑。"""
    h._play_csp = ""
    if not host_ok(h):
        _say(h, 403, "這個網址名稱不是這個網站的")
        return True
    s = side(h)
    if s in ("", "files") and h.command == "POST" and urlsplit(h.path).path == BEAT:
        beat(h)
        return True
    if s != "play" and urlsplit(h.path).path == KEEPER and h.command in ("GET", "HEAD") and not h._on_art_host():
        _keeper(h)
        return True
    if s in ("", "art"):
        return False
    play, files, redirect = conf()
    if s == "files":
        if not redirect or h.command not in ("GET", "HEAD"):
            return False
        hit, real = find(h)
        if not hit or not hit[1] or os.path.splitext(real)[1].lower() in STAY:
            return False
        q = urlsplit(h.path).query
        to = play + "/" + quote("/".join([hit[0], PLAY] + hit[1])) + ("/" if os.path.isdir(real) else "") + ("?" + q if q else "")
        h.send_response(302)
        h.send_header("Location", to)
        h.send_header("Content-Length", "0")
        h.end_headers()
        return True
    if h.command not in ("GET", "HEAD"):
        _say(h, 403, "這個網址只放遊戲，不收任何動作")
        return True
    if h._who_is()[0] != "owner":
        _say(h, 403, "要本人登入才能玩")
        return True
    if urlsplit(h.path).path == KEEPER:
        _keeper(h)
        return True
    if urlsplit(h.path).path == SAVE_PAGE:
        _save_page(h, files)
        return True
    hit, real = find(h)
    if not _allowed(hit, real):
        _say(h, 403, "這個網址只放遊戲")
        return True
    if os.path.isdir(real) and not os.path.isfile(os.path.join(real, "index.html")):
        _say(h, 404, "這裡沒有可以玩的版本")
        return True
    return False


def opened_ok(h, final):
    """檔案已經開好、要送之前再看一次真正的位置（判斷之後、開檔之前被換掉也擋得住）。final＝開著的檔的真實路徑。"""
    if side(h) != "play":
        return True
    return bool(final) and _allowed(_inside(final, h.directory), final)


def headers(h):
    """這次回應要多帶的標頭。"""
    s = side(h)
    if not s:
        return []
    play, files, _ = conf()
    if s in ("files", "art"):
        return [("Content-Security-Policy", "frame-ancestors 'self'")]
    return [("Content-Security-Policy", getattr(h, "_play_csp", "") or "frame-ancestors 'self' %s" % files),
            ("X-Content-Type-Options", "nosniff"), ("Origin-Agent-Cluster", "?1"), ("Referrer-Policy", "no-referrer")]
