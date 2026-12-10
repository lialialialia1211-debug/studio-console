"""送出前的檢查（本人 2026-12-03 同意：能用程式看出來的規則由工具擋，不靠 AI 記得）。

console_show.py 與 console_asset.py 在動手前呼叫這裡的函式；不合格就印出原因與正確做法並結束，不送出、不登錄。
每一則訊息同時就是那條規則的說明，所以這些規則不用另外寫進每格必讀的檔案。
"""
import os
import re
import sys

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


def check_asset_is_final(status):
    """規則：資產庫只放確認過的定稿，候選與中間稿不登。"""
    if status in ("候選", "要重做", "作廢"):
        sys.exit(
            ("沒有登錄。資產庫只放 %s 或美術同事確認過的定稿（狀態 定稿 或 使用中）。\n"
             "候選稿與中間稿請用 console_show.py 送審（--pick 或 --images），定案後再來登。\n"
             "既有資產要標成「要重做」或「作廢」請用 --set <資產id> status=…。") % _owner())
