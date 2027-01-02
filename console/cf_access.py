"""驗 Cloudflare Access 簽發的登入憑證（12-06 總監派；C13 安全設計與程式格二指出的底層問題）。

問題：伺服器原本只看 Cf-Access-Authenticated-User-Email 這個欄位認本人。這台電腦上的程式直接打 127.0.0.1、自己填這個欄位，
就會被當成本人（Cloudflare 通道也是從本機連進來，來源位址分不出來）。
做法（照 Cloudflare 官方文件「Validate JWTs」，12-06 查過）：
  - 憑證在請求標頭 Cf-Access-Jwt-Assertion（文件建議看標頭、不看 CF_Authorization cookie）。
  - 公開金鑰：https://<team>.cloudflareaccess.com/cdn-cgi/access/certs 的 "keys"（JWK，RS256），用憑證標頭的 kid 找對應那一把。
    Cloudflare 每 6 週換一次金鑰，舊的再留 7 天，兩把同時公布。
  - 檢查：簽章（RS256、kid 對到的金鑰）、iss＝https://<team>.cloudflareaccess.com、aud 含本應用的 AUD tag、exp 未過、nbf 已到；
    憑證裡的 email 要是本人信箱，而且跟 Cf-Access-Authenticated-User-Email 一致（兩者都有時）。

設定（console_config.json 的 cf_access；值不寫死在程式）：
  mode         "observe"（預設）＝照舊放行，只記錄驗得過驗不過；"enforce"＝驗不過就不當本人（伺服器回 403）；"off"＝完全不驗、不記。
  team_domain  例："yourteam" 或 "yourteam.cloudflareaccess.com"（Zero Trust 的 team 名稱）
  aud          本人中控台那個 Access 應用的 Application Audience (AUD) Tag；可以是一串或清單（多個應用共用同一台伺服器時）
  certs_url    選填，預設由 team_domain 組出；只接受 https，或測試用的 http://127.0.0.1
切到 enforce 是改設定，由使用者本人改。

設定壞掉時照「上次有效的模式」走（程式格二 12-06 重測：以前一律退回 observe，等於偷偷放行）：
  - 設定檔明確寫了 mode 而且讀得懂，才算數。寫成 enforce 時在 console 資料夾留記號 cf_access_mode.state.json（不進版本）。
  - 之後設定檔不見、不是 JSON、最外層或 cf_access 不是物件、沒寫 mode、mode 是不認得的值（enforced、數字、空值…）：
    記號是 enforce 就繼續擋；原因寫進紀錄，也顯示在中控台頁面上方（伺服器的 state 回應帶 cf_warn）。記號壞掉也當 enforce。
  - 沒有 enforce 記號（從來沒切過）時，照以前預設 observe；設定讀不懂或 mode 不認得也會在頁面上方提醒。
  - console 裡少了這個檔（cf_access.py）而記號是 enforce：伺服器（files_web_server._cf_owner_ok）遠端一律擋並寫原因。
  怎麼退回：
    1) 把 console_config.json 的 cf_access.mode 明確改成 "observe"（要是讀得懂的 JSON），存檔就生效，不用重啟；記號跟著改回 observe。
    2) 在這台電腦直接開 http://127.0.0.1:<port>：那條路看的是本機直連，不看登入欄位，enforce 與設定壞掉都不影響。
  明確寫 "off" 也算數：不驗也不記，記號寫成 off（之後設定壞掉就照 off 以外的預設 observe，因為上次有效的不是 enforce）。
  記號在伺服器讀到設定是 enforce 的那一刻就寫：伺服器啟動時一次，之後每秒看一次設定有沒有改（start_watch），不等請求進來。
  已知且接受（總監 12-06 判定）：
    - 記號檔被刪掉、再加上設定壞掉：沒有記號可依，退回 observe。能刪那個檔的人本來就能改設定。
    - 設定壞掉時 team、aud 也讀不到，所以本人的真憑證同樣 403；本人要回這台電腦直接開 127.0.0.1，或把設定修好。

金鑰快取與輪替：
  - 記在記憶體，依 kid 查。每 6 小時重抓一次（抓到就整份換掉：Cloudflare 撤下的舊金鑰跟著消失）。
  - 憑證的 kid 不在快取裡：馬上重抓一次（新金鑰剛上線）；10 秒內最多抓一次，免得偽造的 kid 讓伺服器一直去抓。
  - 抓的時候不拿著快取的鎖：同時進來的請求照用快取，不會被慢的金鑰網址卡住（只有觸發抓取的那個請求等，最多 4 秒）。
    快取裡完全沒有這把金鑰的請求（例如伺服器剛啟動時同時進來的）則等那一次抓完再驗，不會先得到「抓不到金鑰」。
  - 抓不到（網路斷、Cloudflare 出狀況）：已經在快取裡的金鑰照用；快取裡沒有這把 → 結果是「抓不到金鑰」。
  - 12-24：每次抓成功另存一份在 cf_access_keys.state.json（公開金鑰，不是秘密；不進版本）。伺服器重開時先讀它，抓不到新的也驗得過，
    免得「剛重開＋金鑰網址剛好不通」把本人擋在外面。超過 7 天的不用（Cloudflare 換金鑰後舊的也只留 7 天）；讀不懂、網址不同就當沒有。
    能改那個檔的人本來就能改設定，所以不另外簽章。伺服器一啟動就先抓一次，不等第一個請求。
抓不到金鑰、沒裝 PyJWT、設定沒填時的行為（寫清楚，免得把本人鎖在外面或誤放）：
  - observe：一律照舊放行（行為跟以前一樣），只記一筆原因。
  - enforce：從 Cloudflare 進來的本人一律不放（寧可擋）；這台電腦直接開 http://127.0.0.1 照舊能用（那條路本來就不當本人，
    看的是本機直連，不看登入欄位）。所以切 enforce 前要先在 observe 看過紀錄都是「驗過」。
紀錄：cf_access_log.jsonl（不進版本）。不寫信箱本身，只寫「本人信箱／別的信箱／沒有」；同一種結果 10 分鐘內只記一次。
  另記憑證裡寫的 iss 與 aud，欄位名標明「未驗證」：那是沒驗過簽章的值，本機程式可以自己簽一張填任何 team，
  只能拿來跟本人實際登入的那幾筆對照，team 名稱要本人認過才能填進設定。
  防灌爆：每 10 分鐘最多記 20 組不同的（iss, aud），超過的不逐一記（那一筆的結果與原因照記，iss、aud 寫「已略過」，
  同一種結果照樣 10 分鐘一次），下一個時間窗開頭寫一行「另有 N 組不同的值已略過」；
  紀錄檔超過 2 MB 就改名成 cf_access_log.jsonl.1（只留最近一份舊的）再重寫。
"""
import json
import os
import re
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.environ.get("CF_ACCESS_LOG") or os.path.join(HERE, "cf_access_log.jsonl")
MARK = os.environ.get("CF_ACCESS_MARK") or os.path.join(HERE, "cf_access_mode.state.json")   # 上次有效的模式（伺服器少了本檔時也讀這個檔名）
KEEP = os.environ.get("CF_ACCESS_KEYS") or os.path.join(os.path.dirname(MARK), "cf_access_keys.state.json")   # 上次抓到的公開金鑰（跟記號同一個資料夾）
KEEP_SEC = 7 * 86400       # 留著的公開金鑰最多用多久
MODES = ("observe", "enforce", "off")
REFRESH_SEC = 6 * 3600     # 定時重抓金鑰
MISS_RETRY_SEC = 10        # kid 對不到時，最快多久再抓一次（新金鑰剛上線最多晚 10 秒認得；亂 kid 也只能讓伺服器每 10 秒抓一次）
FETCH_TIMEOUT = 4
LEEWAY = 30                # 時鐘誤差容許秒數（exp／nbf）
LOG_EVERY = 600            # 同一種結果多久記一次；也是 iss／aud 上限的時間窗
PEEK_MAX = 20              # 每個時間窗最多記幾組不同的（iss, aud）
LOG_MAX_BYTES = 2 * 1024 * 1024   # 紀錄檔超過這個大小就輪替（留一份 .1）
WATCH_SEC = 1.0            # 伺服器每隔多久看一次設定（讀到 enforce 就寫記號）

try:
    import jwt as _jwt                      # PyJWT
    from jwt.algorithms import RSAAlgorithm as _RSA
except Exception:  # noqa: BLE001 -- 沒裝就是「沒有驗證工具」，行為見上面
    _jwt, _RSA = None, None

_lock = threading.Lock()       # 只護快取與狀態，抓金鑰時不拿著
_fetching = threading.Lock()   # 同一時間只有一個請求去抓
# 驗簽章固定在這一條執行緒做（12-29）：加密套件會替每一條驗過簽章的執行緒留約 1.2 KB，執行緒結束也不還；
# 網站每個請求都是新執行緒，以前在請求自己那條驗，一天三十幾萬個請求就多佔三、四百 MB
_one = ThreadPoolExecutor(1, thread_name_prefix="cf_access_verify")
_keys = {}                 # kid -> 公開金鑰物件
_state = {"ok_at": 0.0, "try_at": 0.0, "url": "", "error": ""}
_logged = {}
_win = {"start": 0.0, "peeks": set(), "skipped": 0}   # iss／aud 上限的時間窗
_log_lock = threading.Lock()
_watch = {"thread": None}


def _cfg():
    import console_config
    c = console_config.get("cf_access", {}) or {}
    return c if isinstance(c, dict) else {}


def _configured():
    """設定檔明確寫的模式：(模式, "")；沒寫或讀不懂：(None, 原因, 算不算出錯)。"""
    import console_config
    d = console_config.load()
    if d is None:
        if not os.path.exists(console_config.CONFIG):
            return None, "設定檔不見", False
        return None, "設定檔讀不懂（不是 JSON，或最外層不是物件）", True
    c = d.get("cf_access")
    if c is None:
        return None, "設定檔沒有 cf_access 這一段", False
    if not isinstance(c, dict):
        return None, "設定檔的 cf_access 不是物件", True
    if "mode" not in c:
        return None, "cf_access 沒寫 mode", False
    m = c.get("mode")
    if not isinstance(m, str) or m.strip().lower() not in MODES:
        return None, "cf_access.mode 是不認得的值（%s）" % _clip(json.dumps(m, ensure_ascii=False), 40), True
    return m.strip().lower(), "", False


def _mark():
    """記號裡的模式；沒有記號回 ""；記號讀不懂當 enforce（寧可擋）。"""
    try:
        with open(MARK, encoding="utf-8") as f:
            d = json.load(f)
    except FileNotFoundError:
        return ""
    except (OSError, ValueError):
        return "enforce"
    m = d.get("mode") if isinstance(d, dict) else None
    return m if m in MODES else "enforce"


def _set_mark(m):
    """寫記號；寫不進去回原因（呼叫的人照樣用 m）。"""
    if _mark() == m:
        return ""
    try:
        tmp = "%s.%d.tmp" % (MARK, threading.get_ident())   # 同時好幾個請求在寫時各用各的暫存檔
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"mode": m, "at": time.strftime("%Y-%m-%dT%H:%M:%S")}, f, ensure_ascii=False)
        os.replace(tmp, MARK)
        return ""
    except OSError as e:
        return "上次有效的模式記號寫不進去（%s）" % type(e).__name__


def effective():
    """(現在生效的模式, 要讓本人看到的警告；沒事是 "")。"""
    m, why, broken = _configured()
    if m:
        err = ""
        if m == "enforce" or os.path.exists(MARK):
            err = _set_mark(m)
        return m, err
    if _mark() == "enforce":
        return "enforce", "%s：照上次有效的模式 enforce 繼續擋遠端登入。要退回，把 cf_access.mode 明確改成 \"observe\"，或在這台電腦直接開 127.0.0.1" % why
    if broken:
        return "observe", "%s：先照預設 observe（照舊放行、只記錄）。請修正 console_config.json 的 cf_access" % why
    return "observe", ""


def mode():
    return effective()[0]


def warning():
    """給伺服器放進頁面（state 回應的 cf_warn）。"""
    try:
        return effective()[1]
    except Exception as e:  # noqa: BLE001
        return "cf_access 讀設定時出錯：%s" % type(e).__name__


def team_url():
    t = str(_cfg().get("team_domain", "") or "").strip().lower()
    for p in ("https://", "http://"):
        if t.startswith(p):
            t = t[len(p):]
    t = t.strip("/")
    if not t:
        return ""
    if "." not in t:
        t += ".cloudflareaccess.com"
    return "https://" + t


def auds():
    a = _cfg().get("aud", [])
    a = [a] if isinstance(a, str) else (a if isinstance(a, list) else [])
    return [str(x).strip() for x in a if str(x).strip()]


def certs_url():
    u = str(_cfg().get("certs_url", "") or "").strip()
    if u:
        if u.startswith("https://") or u.startswith("http://127.0.0.1:") or u.startswith("http://127.0.0.1/"):
            return u
        return ""   # 不接受別的 http 網址（設定打錯不能變成去抓任意位址）
    t = team_url()
    return t + "/cdn-cgi/access/certs" if t else ""


def _fetch(url, keep=True):
    req = urllib.request.Request(url, headers={"User-Agent": "console-cf-access/1"})
    with urllib.request.urlopen(req, timeout=FETCH_TIMEOUT) as r:
        d = json.loads(r.read(1024 * 1024).decode("utf-8"))
    out = _parse(d.get("keys") if isinstance(d, dict) else None)
    if not out:
        raise ValueError("金鑰清單是空的")
    if keep:
        _keep(url, d["keys"])
    return out


def _parse(keys):
    out = {}
    for k in keys if isinstance(keys, list) else []:
        if isinstance(k, dict) and k.get("kid") and k.get("kty") == "RSA":
            out[str(k["kid"])] = _RSA.from_jwk(json.dumps({x: k[x] for x in ("kid", "kty", "n", "e") if x in k}))
    return out


def _keep(url, keys):
    """把這次抓到的公開金鑰存檔，下次開伺服器時先用。寫不進去不影響驗證。"""
    tmp = "%s.%d.%d.state.json" % (KEEP, os.getpid(), threading.get_ident())
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"url": url, "at": time.time(), "keys": [{x: k[x] for x in ("kid", "kty", "n", "e") if x in k} for k in keys if isinstance(k, dict)]}, f)
        os.replace(tmp, KEEP)
    except OSError:
        try:
            os.remove(tmp)
        except OSError:
            pass


def kept(url=None):
    """上次存的公開金鑰 (kid -> 金鑰, 抓到的時間)；沒有、太舊、讀不懂、別的網址抓的：None。"""
    try:
        with open(KEEP, encoding="utf-8") as f:
            d = json.load(f)
        if d["url"] != (url or certs_url()) or not -60 <= time.time() - float(d["at"]) <= KEEP_SEC:
            return None
        got = _parse(d["keys"])
        return (got, float(d["at"])) if got else None
    except Exception:  # noqa: BLE001 -- 沒有檔、壞掉、沒裝 PyJWT：都當沒有
        return None


def _key(kid, now):
    """kid 對到的公開金鑰；抓不到回 None。定時重抓、對不到馬上重抓（10 秒最多一次）、抓失敗時沿用快取。
    抓的時候不拿著 _lock：別的請求照用快取，不會被慢的金鑰網址卡住。"""
    url = certs_url()
    with _lock:
        if url != _state["url"]:   # 設定換了網址：快取作廢
            _keys.clear()
            _state.update(url=url, ok_at=0.0, try_at=0.0, error="")
            old = kept(url) if url else None   # 剛啟動：先用上次留著的；ok_at 仍是 0，所以照樣馬上去抓新的
            if old:
                _keys.update(old[0])
        stale = now - _state["ok_at"] > REFRESH_SEC
        miss = kid not in _keys
        need = bool(url) and (stale or miss) and (not _state["try_at"] or now - _state["try_at"] >= MISS_RETRY_SEC)
        have = _keys.get(kid)
        # 記「試過了」跟拿抓取鎖要同一步做完：分兩步的話，另一個請求會看到「剛試過、也沒人在抓」而直接得到抓不到金鑰（12-24 04:14 那一筆）
        need = need and _fetching.acquire(blocking=False)
        if need:
            _state["try_at"] = now
    if not need:
        if have is None and _fetching.locked():
            # 快取裡完全沒有這把、別的請求正在抓（例如伺服器剛啟動兩個請求同時進來）：等那一次抓完再看，最多 FETCH_TIMEOUT 多 1 秒。
            # 已經有金鑰的請求不會走到這裡，照樣不等（12-06：以前這種請求直接得到「抓不到金鑰」，enforce 下會被擋一次）
            if _fetching.acquire(timeout=FETCH_TIMEOUT + 1):
                _fetching.release()
            with _lock:
                return _keys.get(kid)
        return have
    try:
        got = _fetch(url)
        with _lock:
            if _state["url"] == url:
                _keys.clear()
                _keys.update(got)
                _state.update(ok_at=now, error="")
    except Exception as e:  # noqa: BLE001
        with _lock:
            _state["error"] = "%s: %s" % (type(e).__name__, str(e)[:120])
    finally:
        _fetching.release()
    with _lock:
        return _keys.get(kid)


def verify(headers, owner_emails, now=None):
    """回 (結果, 原因)。結果："ok"＝驗過而且是本人；"bad"＝憑證有、但驗不過（偽造、過期、別的 aud、別的信箱…）；
    "missing"＝沒有憑證（只帶了登入欄位）；"nokey"＝抓不到對應的公開金鑰；"nolib"＝沒裝 PyJWT；"unset"＝設定沒填 team_domain 或 aud。"""
    now = time.time() if now is None else now
    tok = (headers.get("Cf-Access-Jwt-Assertion") or "").strip()
    if not tok:
        return "missing", "沒有 Cf-Access-Jwt-Assertion 憑證"
    if _jwt is None:
        return "nolib", "這台沒裝 PyJWT，驗不了"
    iss, aud = team_url(), auds()
    if not iss or not aud or not certs_url():
        return "unset", "cf_access 設定沒填 team_domain 或 aud"
    try:
        h = _jwt.get_unverified_header(tok)
    except Exception as e:  # noqa: BLE001
        return "bad", "憑證格式不對：%s" % type(e).__name__
    if h.get("alg") != "RS256" or not h.get("kid"):
        return "bad", "憑證的演算法或 kid 不對"
    key = _key(str(h["kid"]), now)
    if key is None:
        return "nokey", "抓不到 kid 對應的公開金鑰" + ("（%s）" % _state["error"] if _state["error"] else "")
    try:
        claims = _one.submit(_jwt.decode, tok, key=key, algorithms=["RS256"], audience=aud, issuer=iss, leeway=LEEWAY,
                             options={"require": ["exp", "iss", "aud"], "verify_iat": False}).result()   # 驗不過的例外照樣從這裡丟出來
    except _jwt.ExpiredSignatureError:
        return "bad", "憑證過期"
    except _jwt.InvalidAudienceError:
        return "bad", "憑證不是這個應用的（aud 不對）"
    except _jwt.InvalidIssuerError:
        return "bad", "憑證不是這個 team 簽的（iss 不對）"
    except _jwt.ImmatureSignatureError:
        return "bad", "憑證還沒生效（nbf）"
    except _jwt.InvalidSignatureError:
        return "bad", "簽章不對"
    except Exception as e:  # noqa: BLE001
        return "bad", "憑證驗不過：%s" % type(e).__name__
    mail = str(claims.get("email") or "").strip().lower()
    head = (headers.get("Cf-Access-Authenticated-User-Email") or "").strip().lower()
    if not mail:
        return "bad", "憑證裡沒有信箱（服務憑證不算本人）"
    if head and head != mail:
        return "bad", "登入欄位的信箱跟憑證裡的不一樣"
    if mail not in owner_emails:
        return "bad", "憑證裡的信箱不是本人"
    return "ok", "驗過"


def _clip(s, n=200):
    return re.sub(r"[\x00-\x1f\x7f]", "", str(s))[:n]


def _peek(headers):
    """憑證裡寫的 iss、aud（不驗簽章，只拿來對照）；沒有憑證或讀不出來回 ("", "")。"""
    tok = (headers.get("Cf-Access-Jwt-Assertion") or "").strip()
    if not tok or _jwt is None:
        return "", ""
    try:
        c = _jwt.decode(tok, options={"verify_signature": False})
    except Exception:  # noqa: BLE001
        return "", ""
    a = c.get("aud", "")
    a = ",".join(str(x) for x in a) if isinstance(a, list) else a
    return _clip(c.get("iss", "")), _clip(a)


def _write(lines):
    """寫紀錄；檔案超過 LOG_MAX_BYTES 先輪替成 .1（只留最近一份）。"""
    try:
        if os.path.getsize(LOG) > LOG_MAX_BYTES:
            os.replace(LOG, LOG + ".1")
    except OSError:
        pass
    try:
        with open(LOG, "a", encoding="utf-8", newline="\n") as f:
            f.write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in lines))
    except OSError:
        pass


def _record(result, why, head_mail, owner_emails, decided, client, m, warn="", peek=("", "")):
    now = time.time()
    with _log_lock:
        out = []
        if now - _win["start"] >= LOG_EVERY:   # 新的時間窗：上一窗略過的寫一行
            if _win["skipped"]:
                out.append({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "result": "略過",
                            "why": "上一個 10 分鐘另有 %d 組不同的值已略過（iss／aud 超過 %d 組不再逐一記）" % (_win["skipped"], PEEK_MAX)})
            _win.update(start=now, peeks=set(), skipped=0)
        if peek not in _win["peeks"]:
            if len(_win["peeks"]) >= PEEK_MAX:   # iss、aud 是對方填的：每窗最多記 PEEK_MAX 組，免得灌爆紀錄
                _win["skipped"] += 1
                # 這一筆本身（結果、原因、放行或擋下）照樣記，只把 iss、aud 換成「已略過」：結果與原因只有固定幾種，灌不爆；
                # 不然先灌滿 20 組，之後的偽造（例如只帶登入欄位）就完全不留紀錄（安全檢查 12-06）
                peek = ("（已略過）", "（已略過）")
            else:
                _win["peeks"].add(peek)
        key = (result, why, decided, warn, peek)
        if now - _logged.get(key, 0) >= LOG_EVERY:
            if len(_logged) > 2000:
                for k in [k for k, t in _logged.items() if now - t >= LOG_EVERY] or list(_logged)[:1000]:
                    _logged.pop(k, None)
            _logged[key] = now
            rec = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "mode": m, "result": result, "why": why, "decided": decided,
                   "mail": "本人信箱" if head_mail in owner_emails else ("別的信箱" if head_mail else "沒有"), "client": client}
            if warn:
                rec["設定警告"] = warn
            if peek[0] or peek[1]:
                rec["iss（未驗證）"], rec["aud（未驗證）"] = peek
            out.append(rec)
        if out:
            _write(out)


def start_watch():
    """伺服器啟動時呼叫：馬上看一次設定（是 enforce 就寫記號），之後每 WATCH_SEC 秒再看（設定檔改了會重讀）。"""
    try:
        effective()
    except Exception:  # noqa: BLE001
        pass
    if _watch["thread"] and _watch["thread"].is_alive():
        return

    def loop():
        try:
            if _jwt is not None and mode() != "off" and auds():
                _key("", time.time())   # 先抓一次公開金鑰，第一個請求不用等
        except Exception:  # noqa: BLE001
            pass
        while True:
            time.sleep(WATCH_SEC)
            try:
                effective()
            except Exception:  # noqa: BLE001
                pass

    _watch["thread"] = threading.Thread(target=loop, name="cf_access_watch", daemon=True)
    _watch["thread"].start()


def request_ok(h, owner_emails=None):
    """高風險動作用（12-07 總監）：這次請求的 Cloudflare 登入憑證驗不驗得過，不看全站模式（observe 也要驗過才算本人）。
    回 (True/False, 原因)。同一條 keep-alive 連線可能連送好幾個請求，所以照兩個標頭記結果，超過 30 秒重驗（憑證會過期）。"""
    key = (h.headers.get("Cf-Access-Jwt-Assertion") or "", h.headers.get("Cf-Access-Authenticated-User-Email") or "")
    memo = getattr(h, "_cf_req_memo", None)
    if memo is None or memo[0] != key or time.time() - memo[3] > 30:
        emails = owner_emails if owner_emails is not None else (getattr(h, "owner_emails", None) or ())
        try:
            res, why = verify(h.headers, emails)
        except Exception as e:  # noqa: BLE001
            res, why = "error", "驗的時候出錯：%s" % type(e).__name__
        memo = (key, res == "ok", _clip(why or "", 120), time.time())
        try:
            h._cf_req_memo = memo
        except Exception:  # noqa: BLE001
            pass
    return memo[1], memo[2]


def refuse_text(why, what=""):
    """高風險動作因為憑證驗不過被擋時給畫面的一句話。"""
    return "%s要本人登入才能按：這次的 Cloudflare 登入憑證驗不過（%s），不算本人" % (what, why or "沒有憑證")


def owner_ok(headers, owner_emails, client=""):
    """伺服器的 _console_auth 在「登入欄位是本人信箱」時問這裡：回 True＝照舊當本人，False＝不當本人（只有 enforce 會回 False）。
    observe 模式不管結果都回 True（行為不變），並記一筆；off 不驗也不記。enforce 下任何意外都算擋。"""
    try:
        m, warn = effective()
    except Exception as e:  # noqa: BLE001 -- 讀設定本身出錯：記號是 enforce 就擋
        m, warn = ("enforce" if _mark() == "enforce" else "observe"), "讀設定時出錯：%s" % type(e).__name__
    if m == "off":
        return True
    head = (headers.get("Cf-Access-Authenticated-User-Email") or "").strip().lower()
    try:
        result, why = verify(headers, owner_emails)
    except Exception as e:  # noqa: BLE001
        result, why = "error", "驗證時出錯：%s" % type(e).__name__
    allow = True if m == "observe" else (result == "ok")
    _record(result, why, head, owner_emails, "放行" if allow else "擋下", client, m, warn, _peek(headers))
    return allow


def status():
    """給說明與測試看：模式、設定是否齊、金鑰快取幾把、上次抓成功的時間、最近的錯誤。"""
    m, warn = effective()
    return {"mode": m, "warn": warn, "mark": _mark(), "team": team_url(), "aud_count": len(auds()), "certs_url": certs_url(),
            "lib": _jwt is not None, "keys": sorted(_keys), "ok_at": _state["ok_at"], "error": _state["error"]}
