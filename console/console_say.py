"""console_say.py <專案> <文字 或 @檔案> [--image 圖檔 …] [--name 顯示名稱]

以「主企劃」身分在控制台對話附加一則訊息。@檔案 = 讀該 UTF-8 文字檔的內容。
--image 可重複：圖會直接顯示在對話裡（本人可點開放大）。只貼圖不說話時，文字給 ""。
"""
import argparse
import os
import shutil
import sys
from datetime import datetime

import console_config as _cfg
import console_lib as L
from console_lib import CONSOLE_DIR, IMG_EXT, DataLock, LEAD_NAME, append_line, data_dir, lead_line, lead_name, project_dir, safe_stem, utf8_stdout


def say_name(project, override=""):
    """顯示名稱：--name 優先；其次 projects.json 的 lead；總監自己的頁（沒設 lead）顯示「總監」而不是「主企劃」
    （12-06 有人問為什麼主企劃跟總監各回一次：總監用這支送的話被標成主企劃）。其他專案照舊。"""
    if override.strip():
        return override.strip()
    n = lead_name(project)
    d = _cfg.director()
    if n == LEAD_NAME and project == d:
        return d
    return n


def main():
    utf8_stdout()
    ap = argparse.ArgumentParser(description="以主企劃身分在控制台說一句話")
    ap.add_argument("project")
    ap.add_argument("text", nargs="?", default="", help="文字，或 @檔案路徑")
    ap.add_argument("--image", action="append", default=[], metavar="圖檔", help="在對話裡貼一張圖（可重複）")
    ap.add_argument("--name", default="", help="顯示名稱（預設照 projects.json 的 lead；沒有就是 主企劃，總監的頁是 總監）")
    a = ap.parse_args()
    text = a.text
    if text.startswith("@"):
        with open(text[1:], encoding="utf-8-sig") as f:
            text = f.read()
    text = text.strip()
    if not text and not a.image:
        ap.error("訊息是空的")
    project = a.project.replace("\\", "/").strip("/")
    # 12-22 對話欄上下兩窗：下窗那一格寫專案名，照格號進它自己那一窗（跟送卡同一個判斷）；--image 的相對路徑照舊以專案算
    home = project_dir(project)
    mine = None if L.split_entry(project) else L.my_window(data_dir(project))
    if mine:
        project = mine[0]["path"]
    data = data_dir(project)
    rec = lead_line(text, name=say_name(project, a.name))
    urls = []
    for n, src in enumerate(a.image):
        p = src if os.path.isabs(src) else os.path.join(home, src)
        if not os.path.isfile(p) or os.path.splitext(p)[1].lower() not in IMG_EXT:
            sys.exit("找不到圖片，或不是 png／jpg／webp／gif：%s" % p)
        day = datetime.now().strftime("%Y%m%d")
        ddir = os.path.join(data, "uploads", day)
        os.makedirs(ddir, exist_ok=True)
        name = "%s_%d_%s%s" % (datetime.now().strftime("%H%M%S_%f")[:10], n + 1, safe_stem(p), os.path.splitext(p)[1].lower())
        shutil.copy2(p, os.path.join(ddir, name))
        urls.append("/%s/%s/data/uploads/%s/%s" % (project, CONSOLE_DIR, day, name))
    if urls:
        rec["images"] = urls
    with DataLock(data):
        append_line(data, "chat.jsonl", rec)
    print(rec["id"])


if __name__ == "__main__":
    main()
