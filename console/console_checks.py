"""送出前的檢查（本人 2026-12-03 同意：能用程式看出來的規則由工具擋，不靠 AI 記得）。

console_show.py 與 console_asset.py 在動手前呼叫這裡的函式；不合格就印出原因與正確做法並結束，不送出、不登錄。
每一則訊息同時就是那條規則的說明，所以這些規則不用另外寫進每格必讀的檔案。
"""
import os
import re
import sys
from urllib.parse import unquote

# 站內文件連結：沒寫主機、或主機是自己的網站／本機
_LINK = re.compile(r"(?:https?://([^/\s]+))?(/?[^\s\"'<>（）()，。；、]*\.html?)(?=$|[\s，。；、）)\"'<>?#])")
import console_config as _cfg  # noqa: E402
from console_config import owner_name as _owner  # 12-04 C4：本人的稱呼讀設定
_OWN_HOSTS = (tuple(_cfg.get("web.own_domains", [])), ("127.0.0.1", "localhost"))  # 12-04 C4：自家網域讀設定（web.own_domains）


def doc_links(texts):
    """Return in-site document links found in the given texts."""
    found = []
    for t in texts:
        for m in _LINK.finditer(t or ""):
            host = m.group(1)
            if host is None or host.endswith(_OWN_HOSTS[0]) or host.startswith(_OWN_HOSTS[1]):
                found.append(m.group(0))
    return found


def check_no_doc_link(project, texts, allow):
    """規則：要本人看的文件要直接顯示在項目裡，不能丟連結叫他點出去。回傳被放行的連結（給呼叫端留紀錄）。"""
    links = doc_links(texts)
    if links and not allow:
        sys.exit(
            "沒有送出。題目或說明裡有站內文件連結：%s\n"
            "%s 要直接在這一項裡看到內容，不要點出去（他 12-02 親口）。\n"
            "請改用：console_show.py %s --doc <專案資料夾底下的相對路徑，例如 文件/某某.html> --title … --context …\n"
            "文件不在這個專案的遠端資料夾裡就先複製進去。\n"
            "如果這條連結只是參考、不是要他點進去看，加 --allow-link 重送（會留紀錄）。" % ("、".join(links), _owner(), project))
    return links


def check_doc_is_html(doc):
    """規則：給本人看的文件一律是網頁格式。"""
    ext = os.path.splitext(doc.split("?")[0].split("#")[0])[1].lower()
    if ext not in (".html", ".htm"):
        sys.exit(
            "沒有送出。--doc 只收網頁格式（.html）：%s\n"
            "給 %s 看的報告一律做成網頁，不給純文字或 Markdown 檔。請先轉成 HTML 再送。" % (doc, _owner()))


def check_doc_exists(project, doc):
    """規則：送出去的文件，檔案要真的在（12-27 總監：網址多寫一層專案名照樣送出，點開是 404）。
    ? 和 # 後面不算；指到資料夾就看裡面的 index.html。回傳那個檔的路徑；別人網站的網址對不了檔，回 None。"""
    import console_lib as L
    raw = doc.replace("\\", "/")
    path, tail = re.match(r"([^?#]*)(.*)", raw, re.S).groups()
    m = re.match(r"https?://([^/]+)(/.*|$)", path)
    if m or path.startswith("//"):
        host = m.group(1) if m else ""
        if not (host.endswith(_OWN_HOSTS[0]) or host.startswith(_OWN_HOSTS[1])):
            return None
        path = m.group(2) or "/"
    elif not path.startswith("/"):
        path = "/%s/%s" % (project, path)
    parts = [x for x in unquote(path).split("/") if x and x != "."]

    def find(ps):
        p = os.path.join(L.remote_root(), *ps)
        if os.path.isdir(p):
            p = os.path.join(p, "index.html")
        return p, ".." not in ps and os.path.isfile(p)

    p, there = find(parts)
    if there:
        return p
    own = [x for x in project.split("/") if x]
    n = len(own)
    hint = "請先把檔案放好，或改成對的網址再送。"
    if n and parts[:n * 2] == own * 2 and find(parts[n:])[1]:
        hint = "專案名多寫了一層。正確的寫法：--doc %s" % ("/".join(parts[n * 2:]) + tail)
    sys.exit("沒有送出。--doc 指到的檔案不在這台電腦上：%s\n找過的位置：%s\n%s" % (doc, os.path.normpath(p), hint))


def check_asset_is_final(status):
    """規則：資產庫只放確認過的定稿，候選與中間稿不登。"""
    if status in ("候選", "要重做", "作廢"):
        sys.exit(
            ("沒有登錄。資產庫只放 %s 或美術同事確認過的定稿（狀態 定稿 或 使用中）。\n"
             "候選稿與中間稿請用 console_show.py 送審（--pick 或 --images），定案後再來登。\n"
             "既有資產要標成「要重做」或「作廢」請用 --set <資產id> status=…。") % _owner())
