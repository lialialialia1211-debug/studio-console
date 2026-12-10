"""開格用哪個帳號、能不能開：橋樑開格、橋樑頁選單、trust_check、中控台精靈第 3 步共用這一段（12-07 總監：畫面的判斷與橋樑的判斷用同一段程式）。

只用標準函式庫。呼叫端把 bridge_settings.json 的內容（dict）交進來。
「這個帳號能不能用」只在 decide() 判斷（12-07 第四輪：名稱、名單、資料夾三種檢查全收在這裡，橋樑不再自己查一次）：
  - 名稱只在 clean_name() 整理一次（角色表、default_account、名單的鍵都一樣）：前後「看不見的字元」去掉再比。
    看不見的字元＝所有空白（半形、全形 U+3000、NEL U+0085、不斷行空白等 Unicode 空白）、控制字元（Cc）、
    格式字元（Cf：BOM U+FEFF、零寬 U+200B～U+200D、U+2060、軟連字號等）、行與段落分隔（Zl、Zp）。
    名稱中間夾著這些字元（一般半形空白除外）就算名稱不對、不開。畫面、精靈、trust_check 都只看這裡算出來的結果。
  - 角色表寫了帳號：用它；名稱不對、不在名單、資料夾有問題（不在使用者資料夾底下、經過捷徑或連結、不存在）就不開。
  - 沒寫帳號、帳號名單（accounts）是空的：用這台電腦平常登入的帳號（extra_env 指定了 CLAUDE_CONFIG_DIR／CODEX_HOME 就照它）。
  - 沒寫帳號、名單有帳號：用 default_account（字串＝只管 Claude 格；{"claude": 名稱, "codex": 名稱} 分開指定）；
    沒指定、或指定的名稱不能用（同上三種）：不開。不會改用別的帳號。
  - PowerShell 格不用帳號：寫了就不開。
resolve() 給畫面用，只回帳號名稱與字，不回資料夾位置；folder() 給橋樑開格用，回資料夾，不能開就丟 ValueError。
限制：開發級的格跑得了任意指令，改得到名單與角色表；這只防寫錯、誤指，不防有心的程式（同一個 Windows 使用者）。
"""
import os
import re
import unicodedata

NO_LIST = "這台電腦平常登入的帳號（沒有帳號名單）"
SET_DIR = "橋樑設定 extra_env 指定的帳號（沒有帳號名單）"
NO_DEFAULT = "沒寫帳號、也沒有預設帳號：不會開"
ENV_VAR = {"claude": "CLAUDE_CONFIG_DIR", "codex": "CODEX_HOME"}
NAME_RE = re.compile(r"[^\x00-\x1f\\/:*?\"<>|]{1,30}")


def _invisible(ch):
    return ch.isspace() or unicodedata.category(ch) in ("Cc", "Cf", "Zs", "Zl", "Zp")


def clean_name(x):
    """帳號名稱 → 去掉前後看不見的字元（定義見檔頭）。不是字串回 ""。"""
    s = x if isinstance(x, str) else ""
    i, j = 0, len(s)
    while i < j and _invisible(s[i]):
        i += 1
    while j > i and _invisible(s[j - 1]):
        j -= 1
    return s[i:j]


def name_problem(x):
    """整理過的名稱還有問題就回原因（給存角色表時告知），沒問題回 ""。"""
    n = clean_name(x)
    if any(_invisible(c) and c != " " for c in n):
        return "名稱中間有看不見的字元"
    if n and not NAME_RE.fullmatch(n):
        return "名稱不對（1～30 字，不能有路徑符號）"
    return ""


def _accounts(settings):
    """帳號名單 {去掉前後空白的名稱: 名單上寫的位置}；值是非空字串的才算。"""
    acc = (settings or {}).get("accounts")
    if not isinstance(acc, dict):
        return {}
    return {clean_name(k): v.strip() for k, v in acc.items() if clean_name(k) and isinstance(v, str) and v.strip()}


def names(settings):
    """帳號名單裡有效的名稱（去掉前後空白）。"""
    return sorted(_accounts(settings))


def default_name(kind, settings):
    """default_account 指給這種格的名稱（去掉前後空白）；沒指定回 ""。"""
    d = (settings or {}).get("default_account")
    n = d.get(kind) if isinstance(d, dict) else (d if kind == "claude" else None)
    return clean_name(n)


def _folder(raw):
    """名單上寫的位置 → (實際資料夾, 不能用的原因)。原因只講狀況，不帶路徑。"""
    home = os.path.abspath(os.path.expanduser("~"))
    ex = os.path.expanduser(raw)
    if not os.path.isabs(ex):
        return "", "在名單裡要寫完整位置（~ 開頭或完整路徑）"
    full = os.path.abspath(ex)
    rel = os.path.relpath(full, home) if os.path.splitdrive(full)[0].lower() == os.path.splitdrive(home)[0].lower() else ".."
    if rel in (".", "..") or rel.startswith(".." + os.sep):
        return "", "的資料夾不在使用者資料夾底下"
    real = os.path.realpath(full)
    if os.path.normcase(real) != os.path.normcase(os.path.join(os.path.realpath(home), rel)):
        return "", "的資料夾經過捷徑或連結"
    if not os.path.isdir(real):
        return "", "的資料夾不存在"
    return real, ""


def decide(kind, account, settings):
    """唯一的判斷。回 {"name": 實際用的帳號名稱（沒有名單時是 ""）, "opens": 會不會開, "label": 畫面上顯示的字,
    "why": 不開的原因（給橋樑的錯誤訊息）, "dir": 帳號資料夾（沒有名單時是 ""）}。dir 只給橋樑與 trust_check，不送到畫面。"""
    if account is not None and not isinstance(account, str):
        return {"name": "", "opens": False, "label": "帳號名稱不對：不會開", "why": "帳號名稱不對（1～30 字，不能有路徑符號）", "dir": ""}
    acct = clean_name(account)
    if kind not in ENV_VAR:
        if acct:
            return {"name": acct, "opens": False, "label": "PowerShell 格不用帳號：不會開",
                    "why": "PowerShell 格不用帳號：角色表的 account 請拿掉", "dir": ""}
        return {"name": "", "opens": True, "label": "", "why": "", "dir": ""}
    lst = _accounts(settings)
    who = "帳號"
    if not acct:
        if not lst:
            ex = (settings or {}).get("extra_env")
            label = SET_DIR if isinstance(ex, dict) and ex.get(ENV_VAR[kind]) else NO_LIST
            return {"name": "", "opens": True, "label": label, "why": "", "dir": ""}
        acct, who = default_name(kind, settings), "預設帳號"
        if not acct:
            return {"name": "", "opens": False, "label": NO_DEFAULT, "dir": "",
                    "why": "這一格沒寫帳號，帳號名單也沒指定%s格的預設帳號（bridge_settings.json 的 default_account）："
                           "不開格，不會默默用任何一個帳號" % ("Claude" if kind == "claude" else "Codex")}
    if name_problem(acct):
        return {"name": acct, "opens": False, "label": "%s名稱不對：不會開" % who, "dir": "",
                "why": "%s名稱不對（1～30 字，不能有路徑符號），不開格" % who}
    if acct not in lst:
        return {"name": acct, "opens": False, "dir": "",
                "label": "%s「%s」不在帳號名單：不會開" % ("" if who == "帳號" else who, acct),
                "why": "%s「%s」不在設定檔的帳號名單裡，不開格（%s）" % (who, acct, "不會改用預設帳號" if who == "帳號" else "不會改用別的帳號")}
    real, bad = _folder(lst[acct])
    if bad:
        return {"name": acct, "opens": False, "label": "%s「%s」%s：不會開" % (who, acct, bad),
                "why": "%s「%s」%s，不開格" % (who, acct, bad), "dir": ""}
    return {"name": acct, "opens": True, "label": acct, "why": "", "dir": real}


def resolve(kind, account, settings):
    """畫面用：{"name", "opens", "label", "why"}，不含資料夾位置。"""
    r = decide(kind, account, settings)
    r.pop("dir", None)
    return r


def folder(kind, account, settings):
    """橋樑開格用：回 (帳號名稱, 帳號資料夾)；沒有名單時是 ("", "")，照 extra_env 或平常登入的帳號。不能開丟 ValueError（訊息不帶路徑）。"""
    r = decide(kind, account, settings)
    if not r["opens"]:
        raise ValueError(r["why"])
    return r["name"], r["dir"]
