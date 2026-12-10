"""座位版中控台（開工清單 B1，本人 12-03 同意）。只在審圖網址（art host）上生效，由 files_web_server.py 在最前面呼叫 handle()。

設計：白名單。座位拿得到的東西只有這個檔案明列的幾樣，其餘路徑照舊由審圖網址原本的規則擋掉。
  GET  /seat/                      座位頁（console/seat.html）
  GET  /__seat/state?chat=<位移>    座位資訊、她自己的對話、美術資產、開放給她的文件、顯卡狀態
  POST /__seat/say   {"text"}      在她自己的對話裡說一句（標她的名字；送給座位對到的那一格 AI）
  GET  /__seat/file/<專案內路徑>     只有 access.static 列的資料夾，以及標了開放給這個座位的文件
  GET  /__seat/pins                釘在圖上的留言（12-04，開工清單 B8）：全部紀錄，同一個 id 以最後一筆為準
  POST /__seat/pin   {"item","label","ver","x","y","text","to"}   在某張圖的某個位置留言；x、y 是 0 到 100 的百分比
  POST /__seat/pin_resolve {"id","resolved"}                      標成已處理／取消
       留言存在 控制台/data/seat/<座位>/pins.jsonl（只增加）。座位沒開時 本人 本人也能留（role 記成 boss）。
       每一則同時寫一行到座位的對話，讓對到的那一格 AI 讀得到。
拿不到：專案的 chat.jsonl（老闆與主企劃的對話）、items、tasks、沒標開放的文件、其他專案、總監頁。
身分：Cloudflare Access 帶的登入身分。唯讀名單上的人不給；座位設定檔不存信箱。
每個動作寫進 console/seats/seats.log。座位設定只由 console_seat.py 改。
"""
import json
import mimetypes
import os
import re
import time
from urllib.parse import parse_qs, quote, unquote, urlsplit
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "console"))
import console_config as _cfg  # 工作單 19：本人的顯示名從設定檔讀
OWNER = _cfg.get("owner.name", "本人")

HERE = os.path.dirname(os.path.abspath(__file__))
# 測試用：SEAT_TEST_DIR 指到另一個資料夾時，讀那裡的 seats.json、紀錄也寫那裡（正式服務不設這個變數）
_DIR = os.environ.get("SEAT_TEST_DIR") or os.path.join(HERE, "console", "seats")
SEATS = os.path.join(_DIR, "seats.json")
LOG = os.path.join(_DIR, "seats.log")
PAGE = os.path.join(HERE, "console", "seat.html")
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".avif", ".mp4", ".webm")   # 12-04 工作單 07：資產庫的影片（只加副檔名，路徑規則不變）
ASSET_DROP = ("source",)          # 本機路徑不外送
MAX_SAY = 4000


def _log(seat, who, what, extra=None):
    rec = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "by": "seat:" + seat, "who": who, "what": what}
    if extra:
        rec.update(extra)
    try:
        with open(LOG, "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except OSError:
        pass


def _load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _seat_for(h):
    """(seat id, seat, who) 或 (None, None, 原因)。現在只有一種對應：審圖網址上有寫入權的登入者 = access.who 為 art_host_writer 的座位。"""
    email, who = h._author()
    if not email:
        return None, None, "沒有登入身分"
    if h._is_viewer():
        return None, None, "唯讀名單上的身分沒有座位"
    for sid, s in (_load(SEATS, {}).get("seats") or {}).items():
        acc = s.get("access") or {}
        if acc.get("who") == "art_host_writer":
            if not s.get("open"):
                # 座位開啟前，只有 本人 本人可以預覽這一頁（只看、不能送出）；用登入信箱判斷，不看顯示名稱
                if email in getattr(h, "owner_emails", ()):
                    return sid, dict(s, _preview=True), who
                return None, None, "座位還沒開啟"
            return sid, s, who
    return None, None, "沒有座位"


def _inside(base, path):
    try:
        return os.path.commonpath([os.path.normcase(os.path.realpath(path)), os.path.normcase(base)]) == os.path.normcase(base)
    except ValueError:
        return False


def _proj(h, seat):
    return os.path.realpath(os.path.join(h.directory, seat["access"]["project"]))


def _doc_ok(d, sid):
    return sid in (d.get("seats") or [])


def _docs(h, seat, sid):
    d = _load(os.path.join(_proj(h, seat), "控制台", "data", "docs.json"), [])
    items = d if isinstance(d, list) else (d.get("docs") or d.get("items") or [])
    return [x for x in items if isinstance(x, dict) and _doc_ok(x, sid)]


def _furl(seat, url):
    """專案內的網址（/專案/…）改成座位能拿的 /__seat/file/…；不是專案內的回空字串。"""
    pre = "/" + seat["access"]["project"] + "/"
    if isinstance(url, str) and url.startswith(pre):
        return "/__seat/file/" + quote(url[len(pre):])
    return ""


def _gpus(home, project):
    """顯卡狀態：別的專案只寫「其他專案」，不露名字。"""
    nm = lambda p: p if p == project else "其他專案"
    out = []
    for g in ((home.get("gpus") or {}).get("items") or []):
        o = {k: g[k] for k in ("name", "online", "pending_total", "vram_free_gb", "vram_total_gb") if k in g}
        o["running"] = sorted({nm(p) for p in g.get("running") or []})
        pend = {}
        for x in g.get("pending") or []:
            pend[nm(x.get("project", ""))] = pend.get(nm(x.get("project", "")), 0) + int(x.get("n") or 0)
        o["pending"] = [{"project": k, "n": v} for k, v in pend.items()]
        out.append(o)
    return {"items": out, "at": (home.get("gpus") or {}).get("at", "")}


def _state(h, sid, seat, who):
    q = {k: v[0] for k, v in parse_qs(urlsplit(h.path).query).items()}
    base = _proj(h, seat)
    data = os.path.join(base, "控制台", "data")
    # 她自己的對話（跟專案的 chat.jsonl 是不同的檔）
    chat_path = os.path.join(data, "seat", sid, "chat.jsonl")
    try:
        off = max(0, int(q.get("chat", "0")))
    except ValueError:
        off = 0
    lines, nxt = [], 0
    if os.path.isfile(chat_path):
        size = os.path.getsize(chat_path)
        if off > size:
            off = 0
        with open(chat_path, "rb") as f:
            f.seek(off)
            raw = f.read()
        cut = raw.rfind(b"\n") + 1
        nxt = off + cut
        for ln in raw[:cut].decode("utf-8", "replace").splitlines():
            try:
                lines.append(json.loads(ln))
            except ValueError:
                pass
    a = _load(os.path.join(data, "assets.json"), [])
    assets = []
    for x in (a if isinstance(a, list) else (a.get("assets") or a.get("items") or [])):
        if not isinstance(x, dict) or x.get("status") == "作廢":
            continue
        y = {k: v for k, v in x.items() if k not in ASSET_DROP}
        y["src"], y["thumb"] = _furl(seat, x.get("src")), _furl(seat, x.get("thumb"))
        y["versions"] = [dict(v, src=_furl(seat, v.get("src")), thumb=_furl(seat, v.get("thumb"))) for v in (x.get("versions") or []) if isinstance(v, dict)]
        assets.append(y)
    docs = [{"title": d.get("title", ""), "note": d.get("note", ""), "updated": d.get("updated", ""), "url": _furl(seat, d.get("url") if str(d.get("url", "")).startswith("/") else "/" + seat["access"]["project"] + "/" + str(d.get("url", "")))}
            for d in _docs(h, seat, sid)]
    home = _load(os.path.join(os.path.realpath(h.directory), "控制台", "home.json"), {})
    play = os.path.isfile(os.path.join(base, "試玩", "最新", "index.html"))
    h._json(200, {"owner": OWNER, "seat": {"id": sid, "name": seat.get("name", ""), "project": seat["access"]["project"], "ai": seat.get("ai_pane", ""), "ai_brief": seat.get("ai_brief", "")},
                  "me": who, "preview": bool(seat.get("_preview")), "chat": lines, "chat_next": nxt, "assets": assets,
                  "cats": _load(os.path.join(data, "asset_categories.json"), {}).get("order", []),
                  "docs": docs, "gpus": _gpus(home, seat["access"]["project"]), "board": h._art_url(),
                  "play": "/__seat/file/" + quote("試玩/最新/") if play else ""})


def _say(h, sid, seat, who):
    if seat.get("_preview"):
        return h._json(403, {"error": "預覽不能送出"})
    host = h._host()
    src = h.headers.get("Origin") or h.headers.get("Referer") or ""
    if urlsplit(src).netloc.split(":")[0].lower() != host or "application/json" not in (h.headers.get("Content-Type") or ""):
        return h._json(403, {"error": "bad origin"})
    try:
        n = int(h.headers.get("Content-Length") or "0")
    except ValueError:
        n = -1
    if n <= 0 or n > 65536:
        return h._json(413, {"error": "too large"})
    try:
        text = str(json.loads(h.rfile.read(n).decode("utf-8")).get("text", "")).strip()[:MAX_SAY]
    except (ValueError, AttributeError):
        text = ""
    if not text:
        return h._json(400, {"error": "empty"})
    d = os.path.join(_proj(h, seat), "控制台", "data", "seat", sid)
    os.makedirs(d, exist_ok=True)
    line = {"at": time.strftime("%Y-%m-%dT%H:%M:%S+08:00"), "who": who, "by": "seat:" + sid, "role": "partner", "text": text}
    with open(os.path.join(d, "chat.jsonl"), "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")
    _log(sid, who, "say", {"chars": len(text)})
    h._json(200, {"ok": True})


def _body(h, limit=65536):
    """同站、JSON、大小都對才回內容（dict）；不對就已經回應並回 None。"""
    src = h.headers.get("Origin") or h.headers.get("Referer") or ""
    if urlsplit(src).netloc.split(":")[0].lower() != h._host() or "application/json" not in (h.headers.get("Content-Type") or ""):
        h._json(403, {"error": "bad origin"})
        return None
    try:
        n = int(h.headers.get("Content-Length") or "0")
    except ValueError:
        n = -1
    if n <= 0 or n > limit:
        h._json(413, {"error": "too large"})
        return None
    try:
        d = json.loads(h.rfile.read(n).decode("utf-8"))
    except ValueError:
        d = None
    if not isinstance(d, dict):
        h._json(400, {"error": "bad json"})
        return None
    return d


def _pins_path(h, seat, sid):
    return os.path.join(_proj(h, seat), "控制台", "data", "seat", sid, "pins.jsonl")


def _pins_read(path):
    out, order = {}, []
    try:
        with open(path, encoding="utf-8") as f:
            for ln in f:
                try:
                    r = json.loads(ln)
                except ValueError:
                    continue
                i = r.get("id")
                if not isinstance(i, str):
                    continue
                if i not in out:
                    order.append(i)
                    out[i] = r
                else:
                    out[i].update(r)
    except OSError:
        pass
    return [out[i] for i in order]


def _append(path, rec):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def _pin(h, sid, seat, who):
    d = _body(h)
    if d is None:
        return
    boss = bool(seat.get("_preview")) or h._author()[0] in getattr(h, "owner_emails", ())
    item, label, text, to = d.get("item"), d.get("label"), str(d.get("text") or "").strip()[:MAX_SAY], d.get("to")
    try:
        x, y = round(float(d.get("x")), 2), round(float(d.get("y")), 2)
    except (TypeError, ValueError):
        return h._json(400, {"error": "bad position"})
    if not (isinstance(item, str) and 0 < len(item) <= 200 and isinstance(label, str) and 0 < len(label) <= 200):
        return h._json(400, {"error": "bad item"})
    if not (0 <= x <= 100 and 0 <= y <= 100) or not text:
        return h._json(400, {"error": "bad position or empty text"})
    if to not in (("ai", "partner") if boss else ("ai", "zhi")):
        return h._json(400, {"error": "bad recipient"})
    ts = time.strftime("%Y-%m-%dT%H:%M:%S+08:00")
    rec = {"id": "p" + time.strftime("%Y%m%d_%H%M%S") + "_%03d" % (int(time.time() * 1000) % 1000), "at": ts, "who": who, "by": "seat:" + sid,
           "role": "boss" if boss else "partner", "item": item, "label": label, "ver": str(d.get("ver") or "")[:500], "x": x, "y": y, "text": text, "to": to}
    where = "位置 左 %s%% 上 %s%%" % (x, y)
    path = d.get("path")
    if path is not None:   # 12-04 畫筆圈選：一筆線，點是 0 到 100 的百分比
        try:
            pts = [[round(float(p[0]), 2), round(float(p[1]), 2)] for p in path]
        except (TypeError, ValueError, IndexError):
            return h._json(400, {"error": "bad path"})
        if not (2 <= len(pts) <= 600) or any(not (0 <= v <= 100) for p in pts for v in p):
            return h._json(400, {"error": "bad path"})
        rec["path"], rec["w"] = pts, d.get("w") if d.get("w") in (3, 6, 12) else 6
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        where = "圈起的範圍 左右 %s%%–%s%%、上下 %s%%–%s%%" % (min(xs), max(xs), min(ys), max(ys))
    _append(_pins_path(h, seat, sid), rec)
    # 同一則寫進座位的對話，對到的那一格 AI 才讀得到；寫給人的也寫，AI 知道有這件事但照規矩不照做
    head = "〔圖上留言" + ("，給 AI" if to == "ai" else "，給 %s，AI 不用照做" % OWNER if to == "zhi" else "，給美術同事，AI 不用照做") + "〕"
    line = {"at": ts, "who": who, "by": "seat:" + sid, "role": rec["role"], "pin": rec["id"],
            "text": "%s項目 %s｜%s｜%s\n%s" % (head, item, label, where, text)}
    _append(os.path.join(_proj(h, seat), "控制台", "data", "seat", sid, "chat.jsonl"), line)
    _log(sid, who, "pin", {"item": item, "to": to, "chars": len(text)})
    h._json(200, {"ok": True, "pin": rec})


def _pin_resolve(h, sid, seat, who):
    d = _body(h)
    if d is None:
        return
    path = _pins_path(h, seat, sid)
    pid = d.get("id")
    if not any(p.get("id") == pid for p in _pins_read(path)):
        return h._json(404, {"error": "no such pin"})
    _append(path, {"id": pid, "resolved": bool(d.get("resolved", True)), "resolved_by": who, "resolved_at": time.strftime("%Y-%m-%dT%H:%M:%S+08:00")})
    _log(sid, who, "pin_resolve", {"pin": pid})
    h._json(200, {"ok": True})


def _range(h, size):
    """單一範圍的 Range（影片要能拖、iPhone 要有這個才播得了）：回 (起, 迄) 或 None＝整個檔；不合法回 False。"""
    m = re.fullmatch(r"bytes=(\d*)-(\d*)", (h.headers.get("Range") or "").strip())
    if not m or not (m.group(1) or m.group(2)):
        return None
    if m.group(1):
        a = int(m.group(1))
        b = min(int(m.group(2)), size - 1) if m.group(2) else size - 1
    else:
        a, b = max(0, size - int(m.group(2))), size - 1
    return (a, b) if a <= b and a < size else False


def _send_file(h, path):
    ctype = mimetypes.guess_type(path)[0] or ("video/webm" if path.lower().endswith(".webm") else "application/octet-stream")
    if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
        ctype += "; charset=utf-8"
    size = os.path.getsize(path)
    rg = _range(h, size) if h.headers.get("Range") else None
    if rg is False:
        h.send_response(416)
        h.send_header("Content-Range", "bytes */%d" % size)
        h.send_header("Content-Length", "0")
        h.end_headers()
        return
    a, b = rg or (0, size - 1)
    h.send_response(206 if rg else 200)
    h.send_header("Content-Type", ctype)
    h.send_header("Content-Length", str(max(0, b - a + 1)))
    h.send_header("Accept-Ranges", "bytes")
    if rg:
        h.send_header("Content-Range", "bytes %d-%d/%d" % (a, b, size))
    h.send_header("Cache-Control", "private, max-age=60")
    h.send_header("X-Content-Type-Options", "nosniff")
    h.end_headers()
    if h.command != "HEAD":
        with open(path, "rb") as f:
            f.seek(a)
            left = b - a + 1
            while left > 0:
                buf = f.read(min(1 << 16, left))
                if not buf:
                    break
                h.wfile.write(buf)
                left -= len(buf)


def _file(h, sid, seat, rel):
    rel = unquote(rel)
    if "\x00" in rel or "\\" in rel or rel.startswith("/") or any(p in ("", ".", "..") or p.startswith(".") for p in rel.rstrip("/").split("/")):
        return h._json(403, {"error": "forbidden"})
    base = _proj(h, seat)
    path = os.path.join(base, *rel.rstrip("/").split("/"))
    ok = False
    for pre in seat["access"].get("static") or []:
        if rel.startswith(pre):
            # 中控台資料夾底下只給圖；其他開放的資料夾（例如試玩）整包給，但不給追蹤檔
            ok = rel.lower().endswith(IMG_EXT) if pre.startswith("控制台/") else not re.search(r"(回饋追蹤\.json|\.jsonl|\.log|\.bak\d*|\.tmp)$", rel)
            break
    if not ok:   # 標了開放給這個座位的文件：只給那一個檔
        want = "/" + seat["access"]["project"] + "/" + rel
        ok = any(str(d.get("url", "")).lstrip("/") in (rel, want.lstrip("/")) for d in _docs(h, seat, sid))
    if not ok or not _inside(base, path):
        return h._json(403, {"error": "forbidden"})
    if os.path.isdir(path):
        path = os.path.join(path, "index.html")
    if not os.path.isfile(path):
        return h._json(404, {"error": "not found"})
    _send_file(h, path)


def handle(h):
    """審圖網址上的請求先經過這裡。回 True = 已經回應；False = 不是座位的路徑，照原本的規則走。"""
    path = urlsplit(h.path).path
    if not (path in ("/seat", "/seat/") or path.startswith("/__seat/")):
        return False
    sid, seat, who = _seat_for(h)
    if sid is None:
        h._json(403, {"error": who, "owner": OWNER})
        return True
    if path in ("/seat", "/seat/"):
        if h.command not in ("GET", "HEAD") or not os.path.isfile(PAGE):
            h._json(405, {"error": "GET only"})
        else:
            if h.command == "GET":
                _log(sid, who, "open page")
            _send_file(h, PAGE)
    elif path == "/__seat/state" and h.command == "GET":
        _state(h, sid, seat, who)
    elif path == "/__seat/say" and h.command == "POST":
        _say(h, sid, seat, who)
    elif path == "/__seat/pins" and h.command == "GET":
        h._json(200, {"pins": _pins_read(_pins_path(h, seat, sid)), "me": who, "boss": bool(seat.get("_preview")), "owner": OWNER})
    elif path == "/__seat/pin" and h.command == "POST":
        _pin(h, sid, seat, who)
    elif path == "/__seat/pin_resolve" and h.command == "POST":
        _pin_resolve(h, sid, seat, who)
    elif path.startswith("/__seat/file/") and h.command in ("GET", "HEAD"):
        _file(h, sid, seat, path[len("/__seat/file/"):])
    else:
        h._json(404, {"error": "no such seat action"})
    return True
