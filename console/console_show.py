"""送一個項目給本人處理（進控制台的「待我處理」），印出項目 id。

  圖片組（逐張可以／不行）
    console_show.py <專案> --images 圖1 圖2 … [--labels 名1 名2 …] --title 標題 [--note 說明]
  文件（通過／要改）
    console_show.py <專案> --doc 相對網址 [--title 標題] [--note 說明]
  文件＋選項（看完直接選，一張卡就好；本人 12-04 19:42）
    console_show.py <專案> --doc 相對網址 --options 甲 乙 丙 [--context 一行背景]
        文件下方的回覆鈕換成這些選項（取代「通過／要改／只送留言」），留言欄照舊
  互動文件（試驗場、可操作的頁面；本人 12-04 21:42 iPhone 實機）
    console_show.py <專案> --doc 相對網址 --fullscreen [--options …]
        手機上一打開就是「放到最大」（底部留回覆鈕與留言，左上角「還原」）；電腦不變
  選圖（從幾張圖裡選一張；看圖選方向一律用這個）
    console_show.py <專案> --pick 圖1 圖2 … --title 標題 [--labels 甲 乙 丙 丁] [--multi] [--note 說明]
  決定題（可帶圖）
    console_show.py <專案> --ask 題目 --options A B C [--title 短標題] [--note 說明]
        [--images 參考圖1 參考圖2 …]            題目上方的參考圖，可點放大
        [--option-image "選項文字=圖檔" …]      可重複；選項變成圖卡（縮圖在上、文字在下）
                                               選項文字已經在 --options 裡的，位置不變；不在的排在最前面
  撤回
    console_show.py <專案> --close <項目id> [--note 原因]

  每一種都可以加：
    --context 文字     一行背景：這題是哪件事、選了會發生什麼（本人切專案回來時靠這行想起來）
    --ref <項目id>     關聯到先前送過的項目，頁面上顯示「相關項目」可點開在旁邊看
    --no-pin           只建立、不自動打開（一樣會列在「待我處理」）

圖片路徑可寫絕對路徑，或相對於專案遠端資料夾。已在遠端資料夾內的圖直接引用；在外面的會複製進 控制台\\data\\img\\。
--doc 的網址相對於專案遠端資料夾（例：文件/立案規格_v1.html），不用寫專案名；檔案不在就不送。指到資料夾會開裡面的 index.html。
決定題沒有附任何圖、而題目看起來跟視覺有關時，會在標準錯誤印一行警告（不擋送出）。
"""
import argparse
import contextlib
import json
import os
import re
import shutil
import sys

import console_lib as L
from console_lib import (CONSOLE_DIR, IMG_EXT, DataLock, append_line, data_dir, lead_line, lead_name, new_id, now_ts, project_dir, reject_local_path,
                         safe_stem, site_path, utf8_stdout, write_json)
from console_config import owner_name as _owner  # 12-04 C4：本人的稱呼讀設定

VISUAL_WORDS = ("外形", "造型", "方向", "顏色", "哪一張", "圖", "外觀", "風格", "配色", "樣式", "長相")


# 工作單 15（本人 12-04 16:49）：一張卡一件事、說明三四行；多題卡每題也要短。超過就擋下並說要怎麼改。
CTX_LEN = 120   # 卡片上方的整段說明（--context）
Q_MIN, Q_MAX, Q_LEN = 2, 6, 60
OPT_MIN, OPT_MAX, OPT_LEN = 2, 4, 30
DETAIL_LEN = 200   # 每題的詳細說明（detail，選填；本人 12-04 23:45）：超過只提醒、照送


BODY_MAX = 6000   # --body-file 的上限（字）

def load_questions(ap, a):
    try:
        with open(a.questions, encoding="utf-8-sig") as f:
            raw = json.load(f)
    except (OSError, ValueError) as e:
        ap.error("--questions 讀不到或不是 JSON：%s" % e)
    if not isinstance(raw, list) or not Q_MIN <= len(raw) <= Q_MAX:
        ap.error("--questions 要是 %d～%d 題的清單（只有一題用 --ask；超過 %d 題請拆成幾件事分開送）" % (Q_MIN, Q_MAX, Q_MAX))
    out = []
    for n, q in enumerate(raw, 1):
        if not isinstance(q, dict):
            ap.error("第 %d 題要寫成 {\"q\":…, \"options\":[…], \"suggest\":…}" % n)
        text = " ".join(str(q.get("q") or "").split())
        opts = [" ".join(str(o).split()) for o in (q.get("options") or [])]
        sug = " ".join(str(q.get("suggest") or "").split())
        if not text:
            ap.error("第 %d 題沒有題目（q）" % n)
        if len(text) > Q_LEN:
            ap.error("第 %d 題有 %d 字，超過 %d 字：請只寫要 %s 選的那一句，背景放 --context 或文件。\n  %s" % (n, len(text), Q_LEN, _owner(), text))
        if not OPT_MIN <= len(opts) <= OPT_MAX or not all(opts):
            ap.error("第 %d 題要有 %d～%d 個選項" % (n, OPT_MIN, OPT_MAX))
        long_ = [o for o in opts if len(o) > OPT_LEN]
        if long_:
            ap.error("第 %d 題的選項超過 %d 字：%s" % (n, OPT_LEN, "、".join(long_)))
        if sug and sug not in opts:
            ap.error("第 %d 題的建議（suggest）要是選項之一：%s" % (n, sug))
        q_out = {"q": text, "options": opts, "suggest": sug}
        # 每題自己的說明（選填）：顯示在題目下、選項上；保留換行，每行去頭尾空白，前後空行去掉
        detail = "\n".join(ln.strip() for ln in str(q.get("detail") or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")).strip("\n")
        if detail:
            if len(detail) > DETAIL_LEN:
                sys.stderr.write("提醒：第 %d 題的說明有 %d 字，超過 %d 字（%s 要的是短卡，長文請放文件另外送）。這次仍然照送。\n" % (n, len(detail), DETAIL_LEN, _owner()))
            q_out["detail"] = detail
        out.append(q_out)
    return out


def _short(q, n=30):
    """沒給短標題時用題目開頭當標題。12-10 雙語：英文題目照字數切會切在字中間，改在 60 字內的最後一個空白切、加「…」。"""
    if len(q) <= n:
        return q
    if q[:n].isascii():
        n2 = 60
        if len(q) <= n2:
            return q
        cut = q[:n2].rsplit(" ", 1)[0]
        return cut.rstrip(",;:") + "…"
    return q[:n]


@contextlib.contextmanager
def locks(*folders):
    """一次拿好幾個資料夾的鎖，順序固定（專案自己的先、第二窗後），重複的只拿一次。"""
    with contextlib.ExitStack() as st:
        for d in dict.fromkeys(folders):
            st.enter_context(DataLock(d))
        yield


def about_code(x):
    """--about 給的專案換成頁面用的代號（控制台/app/config.json）；寫錯就不送，免得分錯案。"""
    x = x.strip().strip("/")
    if not x:
        return ""
    try:
        with open(os.path.join(L.remote_root(), CONSOLE_DIR, "app", "config.json"), encoding="utf-8") as f:
            ps = json.load(f)["projects"]
    except (OSError, ValueError, KeyError) as e:
        sys.exit("--about 讀不到專案清單，沒有送出：%s" % e)
    for p in ps:
        if x.lower() in (str(p.get("code", "")).lower(), str(p.get("name", "")).lower(), str(p.get("path", "")).lower()):
            return p["code"]
    sys.exit("--about 沒有「%s」這一案，沒有送出。可以寫：%s" % (x, "、".join("%s（%s）" % (p.get("code"), p.get("name")) for p in ps)))


def main():
    utf8_stdout()
    ap = argparse.ArgumentParser(description="送一個項目給本人處理（圖片組／文件／選圖／決定題），或撤回")
    ap.add_argument("project")
    ap.add_argument("--images", nargs="+", metavar="圖", help="圖片組的圖；跟 --ask 一起用時是題目的參考圖")
    ap.add_argument("--labels", nargs="*", default=[], metavar="名稱", help="每張圖的名稱（預設用檔名；--pick 預設 甲乙丙丁…）")
    ap.add_argument("--doc", metavar="相對網址")
    ap.add_argument("--pick", nargs="+", metavar="圖", help="選圖：從這幾張裡選")
    ap.add_argument("--multi", action="store_true", help="--pick 可複選")
    ap.add_argument("--ask", metavar="題目")
    ap.add_argument("--options", nargs="+", metavar="選項")
    ap.add_argument("--option-image", action="append", default=[], metavar="選項文字=圖檔", help="可重複；選項圖卡")
    ap.add_argument("--context", default="", help="一行背景說明")
    ap.add_argument("--name", default="", help="送件人的顯示名稱（預設照 projects.json 的 lead，沒有就是主企劃）")
    ap.add_argument("--ref", default="", metavar="項目id", help="相關的先前項目")
    ap.add_argument("--questions", metavar="題目檔.json",
                    help="一張卡好幾題（工作單 15）：[{\"q\":\"題目\",\"options\":[\"甲\",\"乙\"],\"suggest\":\"甲\",\"detail\":\"這題的說明（選填，可換行，200 字內）\"}, …]；不能跟 --doc 一起用")
    ap.add_argument("--task", default="", metavar="工作id", help="這一項是哪件工作在等本人（console_task 的 id）：送出時那件工作改成「等本人決定」，"
                    "本人回覆後伺服器改成「本人已回覆，等這格接手」（工作單 16）")
    ap.add_argument("--tick-option", dest="tick_option", default="", metavar="選項文字", help="配 --task：這件停在等本人打勾時，本人選了這個選項才算打勾"
                    "（要跟 --options 其中一個一字不差）。沒指定的話，選什麼都不算打勾")
    ap.add_argument("--tick-pass", dest="tick_pass", action="store_true", help="配 --doc 與 --task：這張文件卡按「通過」就是打勾。沒寫的話，按通過不算打勾")
    ap.add_argument("--about", default="", metavar="專案", help="這張卡在講哪一案（代號、名稱或資料夾都可以）；總監送的卡會照這個分到那一案。不寫就照標題猜")
    ap.add_argument("--title", default="")
    ap.add_argument("--note", default="")
    ap.add_argument("--no-pin", action="store_true")
    ap.add_argument("--body-file", metavar="檔或-", help="只配 --doc：卡片上直接列出的短文字（UTF-8，空行分段，最多 %d 字；- 是從標準輸入讀）。"
                    "手機上有這段就直接顯示、不用按了才載入（例：模型寫的幾個版本）" % BODY_MAX)
    ap.add_argument("--fullscreen", action="store_true", help="只配 --doc：可操作的頁面（試驗場等），手機上一打開就放到最大")
    ap.add_argument("--keep-ref", action="store_true", help="--ref 指到的舊項目還開著時不要自動撤回（預設會撤，因為新項目取代了它）")
    ap.add_argument("--close", metavar="項目id", help="撤回一個項目；本人還沒回的一定要加 --note 寫原因")
    ap.add_argument("--allow-link", action="store_true", help="題目裡的站內文件連結只是參考、不是要本人點出去看時才加；會留紀錄")
    ap.add_argument("--list", action="store_true", help="列出本人還沒回的項目（id、類型、建立時間、標題）")
    a = ap.parse_args()
    if a.list:
        from console_lib import list_items
        try:
            rows = list_items(a.project, "open")
        except ValueError as e:
            sys.exit(str(e))
        subs = [] if L.split_entry(a.project) else L.split_windows(data_dir(a.project.replace("\\", "/").strip("/")), on_only=True)
        rows = [(it, "") for it in rows] + [(it, "\t（%s送的）" % p.get("name")) for p, _d in subs for it in list_items(p["path"], "open")]
        if not rows:
            print("沒有還沒回的項目")
        for it, win in rows:
            print("%s\t%s\t%s\t%s%s" % (it.get("id"), it.get("type", ""), it.get("created", ""), it.get("title", ""), win))
        return
    if a.questions and a.doc:
        ap.error("文件裡掛題目的版本不做（12-04 16:44 定）：要問就只用 --questions，文件另外用 --doc 送")
    modes = [m for m, v in (("ask", a.ask), ("pick", a.pick), ("doc", a.doc), ("close", a.close), ("multi", a.questions)) if v is not None]
    if len(modes) > 1:
        ap.error("--ask／--pick／--doc／--close／--questions 只能給一種")
    qs = load_questions(ap, a) if a.questions else None
    if len(" ".join(a.context.split())) > CTX_LEN:  # 本人 12-04 16:49：一張卡一件事、說明三四行
        msg = "--context 有 %d 字，超過 %d 字（%s 要的是三四行看得完）。" % (len(" ".join(a.context.split())), CTX_LEN, _owner())
        # 12-08 本人選「做這三項」：以前只提醒照送，改成一律擋下（--doc 的 --note 不在這條）
        ap.error(msg + "沒有送出。改法：一張卡只講一件事——把說明拆成幾張卡各自送（每張 --context %d 字內），細節放文件用 --doc 另外送。" % CTX_LEN)
    mode = modes[0] if modes else ("images" if a.images else None)
    if mode is None:
        ap.error("要給 --images、--doc、--pick、--ask 或 --close 其中一種")
    body = ""
    if a.body_file:
        if mode != "doc":
            ap.error("--body-file 只能跟 --doc 一起用")
        if a.body_file == "-":
            body = sys.stdin.buffer.read().decode("utf-8", "replace")
        else:
            with open(a.body_file, encoding="utf-8") as f:
                body = f.read()
        body = body.replace("\r\n", "\n").strip()
        if len(body) > BODY_MAX:
            ap.error("--body-file 有 %d 字，超過 %d 字；長的內容放文件本身" % (len(body), BODY_MAX))
    if a.fullscreen and mode != "doc":
        ap.error("--fullscreen 只能跟 --doc 一起用")
    if a.tick_pass:   # 文件卡直接當打勾卡：「通過／要改」改成兩個寫明結果的選項
        if mode != "doc" or a.options or a.tick_option:
            sys.exit("--tick-pass 只能跟 --doc 一起用，而且不能再帶 --options 或 --tick-option")
        a.options, a.tick_option = ["通過", "要改"], "通過"
    if a.tick_option and not a.task:
        sys.exit("--tick-option、--tick-pass 要配 --task（哪件工作在等打勾）")
    if a.options and mode not in ("ask", "doc"):
        ap.error("--options 只能跟 --ask 或 --doc 一起用")
    if a.images and mode not in ("images", "ask"):
        ap.error("--images 只能單獨用（圖片組），或搭配 --ask 當參考圖")
    project = a.project.replace("\\", "/").strip("/")
    # 12-22 對話欄上下兩窗：project＝卡片上的網址與相對路徑照哪個專案算；store＝卡存在哪一窗（回覆就寫回那一窗的對話）。
    # 照送卡這一格的格號判斷，不看名字；直接寫 <專案>/<第二窗> 也可以。沒開第二窗的專案兩個一樣，跟以前相同。
    ent = L.split_entry(project)
    if ent:
        store, project = project, ent["parent"]
        if ent.get("split") is not True:
            sys.exit("「%s」這一窗已經關掉，沒有送出；請用專案名「%s」" % (store, project))
    else:
        mine = L.my_window(data_dir(project))
        store = mine[0]["path"] if mine else project
    who = a.name.strip() or lead_name(store)
    pdir = project_dir(project)
    base, data = data_dir(project), data_dir(store)   # base＝專案自己的 data（工作清單在這）

    if mode == "close":
        data = L.item_data(base, a.close) or data   # 卡在哪一窗送的，就在哪一窗撤回、寫那一行
        p = os.path.join(data, "items", os.path.basename(a.close) + ".json")
        with locks(base, data):
            if not os.path.isfile(p):
                sys.exit("找不到這個項目：%s" % a.close)
            with open(p, encoding="utf-8") as f:
                item = json.load(f)
            if item.get("status") == "closed":
                sys.exit("這個項目已經撤回過了")
            was = item.get("status")
            if was == "open" and not a.note.strip():   # 12-22（總監，本人 15:47）：撤一張他還沒回的卡，頁面上要說得出為什麼
                sys.exit("沒有撤回：這張 %s 還沒回，撤掉一定要寫原因（會直接顯示給他看）。\n用法：console_show.py %s --close %s --note \"一句話原因，例如：題目寫錯，等一下重送\"\n"
                         "是要換成新的一張，就直接送新卡並加 --ref %s，舊的會自動撤、原因自動寫好。" % (_owner(), a.project, a.close, a.close))
            ts = now_ts()
            item.update(status="closed", closed_at=ts, closed_by="企劃撤回", closed_note=a.note.strip(), updated=ts)
            if was == "answered":
                item["closed_after_answer"] = True
            write_json(p, item)
            append_line(data, "chat.jsonl", lead_line("〔撤回〕%s%s" % (item.get("title") or a.close, "：" + a.note.strip() if a.note.strip() else ""),
                                                       kind="close", item=a.close, name=who))
        print(a.close)
        return

    # 送出前的檢查（本人 12-03 同意由工具擋；規則與訊息在 console_checks.py）
    import console_checks as CK
    if mode == "doc":
        reject_local_path(a.doc, "--doc")
        CK.check_doc_is_html(CK.check_doc_exists(project, a.doc) or a.doc)
    else:
        passed = CK.check_no_doc_link(
            a.project, [a.ask or "", a.title, a.context, a.note] + list(a.options or []) + [x.partition("=")[0] for x in a.option_image]
            + [t for q in (qs or []) for t in [q["q"]] + q["options"]],
            a.allow_link)
        if passed:
            append_line(data, "link_exceptions.log", {"at": now_ts(), "links": passed, "title": a.title})

    about = about_code(a.about)
    iid = new_id("i")
    count = [0]

    def image(src):
        """URL of one image (copied into data/img/ when it lives outside the remote root)."""
        p = src if os.path.isabs(src) else os.path.join(pdir, src)
        if not os.path.isfile(p):
            sys.exit("找不到圖片：%s" % p)
        if os.path.splitext(p)[1].lower() not in IMG_EXT:
            sys.exit("不是支援的圖片格式（png jpg webp gif）：%s" % p)
        count[0] += 1
        url = site_path(p)
        if url is None:
            idir = os.path.join(data, "img")
            os.makedirs(idir, exist_ok=True)
            name = "%s_%02d_%s%s" % (iid, count[0], safe_stem(p), os.path.splitext(p)[1].lower())
            shutil.copy2(p, os.path.join(idir, name))
            url = "/%s/%s/data/img/%s" % (store, CONSOLE_DIR, name)
        return url, os.path.splitext(os.path.basename(p))[0]

    item = {"id": iid, "title": a.title.strip(), "note": a.note.strip(), "created": now_ts(), "status": "open", "by": who}
    if L.split_windows(base, on_only=True) and os.environ.get("HERDR_PANE_ID"):
        item["from_pane"] = L.pane_now(os.environ["HERDR_PANE_ID"].strip())
    if about:
        item["about"] = about
    if a.context.strip():
        item["context"] = " ".join(a.context.split())
    if a.ref:
        ref = os.path.basename(a.ref)
        rp = os.path.join(L.item_data(base, ref) or data, "items", ref + ".json")   # 可以指到另一窗的卡
        if not os.path.isfile(rp):
            sys.exit("--ref 找不到這個項目：%s" % a.ref)
        with open(rp, encoding="utf-8") as f:
            item.update(ref=ref, ref_title=str(json.load(f).get("title") or ref))

    if mode == "images":
        imgs = []
        for n, src in enumerate(a.images):
            url, stem = image(src)
            imgs.append({"src": url, "label": a.labels[n] if n < len(a.labels) else stem, "ok": None, "note": ""})
        item.update(type="images", images=imgs, overall="")
        item["title"] = item["title"] or "圖片組"
        pin_text = "〔請看〕圖片組：%s（%d 張）" % (item["title"], len(imgs))
    elif mode == "pick":
        if len(a.pick) < 2:
            ap.error("--pick 至少要兩張圖")
        default = "甲乙丙丁戊己庚辛壬癸"
        imgs = []
        for n, src in enumerate(a.pick):
            url, stem = image(src)
            imgs.append({"src": url, "label": a.labels[n] if n < len(a.labels) else (default[n] if n < len(default) else str(n + 1)), "file": stem, "note": ""})
        item.update(type="pick", images=imgs, multi=bool(a.multi), choices=None, overall="")
        item["title"] = item["title"] or "選圖"
        pin_text = "〔請選圖〕%s（%d 張%s）" % (item["title"], len(imgs), "，可複選" if a.multi else "選一張")
    elif mode == "multi":
        if not item["title"]:
            ap.error("--questions 要給 --title（一句話講這件事）")
        item.update(type="multi", questions=qs, answers=None)
        pin_text = "〔請決定〕%s（%d 題）" % (item["title"], len(qs))
    elif mode == "doc":
        url = a.doc.replace("\\", "/")
        if not re.match(r"^(https?:)?/", url):
            url = "/%s/%s" % (project, url)
        item.update(type="doc", url=url)
        item["title"] = item["title"] or os.path.splitext(os.path.basename(url.split("?")[0].rstrip("/")))[0] or "文件"
        pin_text = "〔請看〕文件：%s" % item["title"]
        if a.fullscreen:
            item["interactive"] = True
        if body:
            item["body"] = body
        if a.options:  # 12-04（本人 19:42）：同一件事一張卡，看文件與選甲乙丙不拆開
            options = [" ".join(o.split()) for o in a.options if o.strip()]
            if len(options) < 2 or len(set(options)) != len(options):
                ap.error("--doc 帶 --options 時至少兩個、不能重複")
            item.update(options=options, choice=None)
            pin_text = "〔請看並選〕文件：%s（%s）" % (item["title"], "／".join(options))
    else:  # ask
        options = [o.strip() for o in (a.options or [])]
        opt_imgs, extra = {}, []
        for spec in a.option_image:
            text, sep, path = spec.partition("=")
            text = text.strip()
            if not sep or not text or not path.strip():
                ap.error('--option-image 要寫成 "選項文字=圖檔"：%s' % spec)
            if text not in options and text not in extra:
                extra.append(text)
            opt_imgs[text] = image(path.strip())[0]
        options = extra + options  # 只用 --option-image 給的圖卡排前面，--options 裡的照原順序接在後面
        if len(options) < 2:
            ap.error("--ask 需要至少兩個選項（--options 或 --option-image）")
        item.update(type="ask", question=a.ask.strip(), options=options, choice=None)
        if a.images:
            item["images"] = [{"src": u, "label": s} for u, s in (image(x) for x in a.images)]
        if opt_imgs:
            item["option_images"] = [opt_imgs.get(o, "") for o in options]
        item["title"] = item["title"] or _short(a.ask.strip())
        pin_text = "〔請決定〕%s" % item["title"]
        if not a.images and not opt_imgs:
            hay = item["title"] + a.ask + " ".join(options)
            if any(w in hay for w in VISUAL_WORDS):
                sys.stderr.write("警告：這題看起來跟視覺有關，請附圖（--images／--option-image／--pick）。這次仍然照送。\n")

    old_home = L.item_data(base, item["ref"]) if item.get("ref") else None
    with locks(base, *([old_home] if old_home else []), data):
        os.makedirs(os.path.join(data, "items"), exist_ok=True)
        if a.task:  # 工作單 16：記住是哪件工作在等本人（工作清單只有專案自己那一份）
            tp = os.path.join(base, "tasks.json")
            try:
                with open(tp, encoding="utf-8") as f:
                    tasks = json.load(f)
            except (OSError, ValueError):
                tasks = []
            tk = next((t for t in tasks if isinstance(t, dict) and t.get("id") == a.task), None)
            if not tk:
                sys.exit("--task 找不到這件工作：%s（用 python console_task.py %s list 看 id）" % (a.task, a.project))
            if tk.get("state") == "done":
                sys.exit("--task 這件工作已經結案：%s" % a.task)
            item["task"] = a.task
            if a.tick_option or tk.get("steps"):
                import console_asks
                try:
                    warn = console_asks.tick_option(base, tk, item, a.tick_option)
                except console_asks.T.TaskError as e:
                    sys.exit(str(e))
                if warn:
                    sys.stderr.write(warn + "\n")
            tk.update(state="waiting_zhi", updated_at=item["created"], waiting_item=iid)
            if tk.get("ask") or tk.get("steps") or tk.get("hold"):   # 01-02 你交辦的事：停在等打勾時送的卡就是那一步的卡
                import console_asks
                console_asks.on_card(a.project, tk, iid, item["created"], bool(item.get("tick_option")))
            write_json(tp, tasks)
        write_json(os.path.join(data, "items", iid + ".json"), item)
        if not a.no_pin:
            write_json(os.path.join(data, "pinned.json"), {"id": iid, "at": item["created"]})
        append_line(data, "chat.jsonl", lead_line(pin_text, kind="pin" if not a.no_pin else "item", item=iid, name=who))
        # 12-03（本人）：新項目取代舊項目時，舊的要同步撤掉，不要一直掛在待處理。
        # 會被撤的：--ref 指到的那一項（除非 --keep-ref）；以及同一份文件先前送過、還開著的項目。
        gone, still = [], []
        for fn in sorted(os.listdir(os.path.join(data, "items"))):
            if not fn.endswith(".json") or fn == iid + ".json":
                continue
            op = os.path.join(data, "items", fn)
            try:
                with open(op, encoding="utf-8") as f:
                    old = json.load(f)
            except (OSError, ValueError):
                continue
            if old.get("status") != "open":
                continue
            by_ref = bool(item.get("ref")) and old.get("id") == item["ref"] and not a.keep_ref
            same_doc = item.get("type") == "doc" and old.get("type") == "doc" and old.get("url") == item.get("url")
            if by_ref or same_doc:
                ts = now_ts()
                old.update(status="closed", closed_at=ts, closed_by="企劃撤回", closed_note="換成新的這張（%s）" % iid, updated=ts, replaced_by=iid)
                write_json(op, old)
                gone.append(str(old.get("title") or old.get("id")))
            elif str(old.get("comment") or "").strip():
                still.append("%s  %s" % (old.get("id"), old.get("title")))
        if old_home and old_home != data and not a.keep_ref:   # --ref 指到另一窗的卡：在那一窗撤掉，也在那一窗寫一行
            op = os.path.join(old_home, "items", item["ref"] + ".json")
            with open(op, encoding="utf-8") as f:
                old = json.load(f)
            if old.get("status") == "open":
                ts = now_ts()
                old.update(status="closed", closed_at=ts, closed_by="企劃撤回", closed_note="換成新的這張（%s）" % iid, updated=ts, replaced_by=iid)
                write_json(op, old)
                append_line(old_home, "chat.jsonl", lead_line("〔撤回〕%s：%s 換了新的一張" % (old.get("title") or item["ref"], who), kind="close", item=item["ref"], name=who))
                gone.append(str(old.get("title") or old.get("id")))
    for t in gone:
        sys.stderr.write("已同步撤回被取代的舊項目：" + t + chr(10))
    if still:
        sys.stderr.write("提醒：下面這些項目 " + _owner() + " 已經留言、但還掛在待處理。這次送的新項目如果就是在回應它，請用 --close <id> --note 原因 撤掉；下次用 --ref <id> 它會自動撤：" + chr(10)
                         + "".join("  " + x + chr(10) for x in still))
    print(iid)


if __name__ == "__main__":
    main()
