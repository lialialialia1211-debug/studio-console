"""橋樑卡進「待我處理」（C8，12-06 總監派）：只在 pane_backend.kind = bridge 時用；Herdr 模式完全不跑。

橋樑模式下有三種要本人知道的事，以前只留在橋樑自己的頁面（只限這台電腦）：
  提醒：某一格太久沒回報（上級是本人）
  越權：某一格要傳話給權限比自己高的格，要本人核准才送
  接回：常駐格掛掉、橋樑自動接回原對話（或一小時內掉太多次停住了）
看門程式（pane_backend.py watchdog，每分鐘）呼叫 sync()：用中控台鑰匙讀橋樑的卡（GET /api/cards），
每張卡在「待我處理」開一個 type=bridge 的項目；同一張卡（uid）只開一次，橋樑那邊同一件事又發生時更新同一項、不開第二項。
卡在橋樑頁按掉了、或橋樑重啟後卡不見了，就把那一項收掉並寫原因。
本人在「待我處理」按下去走 bridge_api.py 的 /__bridge/card：伺服器先確認本人登入，再用中控台鑰匙請橋樑照橋樑頁的同一條路處理。

項目放哪個專案：中控台設定 pane_backend.cards_project（例：總監）；沒設就放那一格自己的專案（要有控制台）。
對照表 bridge_cards.state.json（uid → 專案、項目）與鎖檔 bridge_cards.state.json.lock，不進版本；同步整段拿鎖，拿不到 3 秒就跳過這一輪。用法：python bridge_cards.py --once（手動同步一次）。
"""
import json
import os
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

STATE = os.environ.get("BRIDGE_CARDS_STATE") or os.path.join(HERE, "bridge_cards.state.json")
OPEN = ("等本人", "提醒")
TITLE = {"提醒": "〔提醒〕%s 太久沒回報", "越權": "〔請核准〕%s 要傳話給權限比較高的格", "接回": "〔接回〕%s 掛掉又被接回"}
DONE = {"已讀": "知道了", "已核准": "核准送出", "已退回": "退回", "已取代": "已取代"}
LOCK_WAIT = 3.0   # 拿不到鎖最多等幾秒；逾時這一輪跳過、不出卡（下一分鐘看門程式會再跑）
_tlock = threading.Lock()


class _Locked:
    """同步的整段（讀橋樑的卡、讀改寫對照表、開／收項目）：同一程序的執行緒用 _tlock，不同程序（看門程式、手動 --once）用鎖檔的
    第一個位元組（Windows msvcrt、其他系統 fcntl；比照 mods/code/api.py 的 _MergeLocked）。拿不到丟 OSError。
    沒有這把鎖時，兩個同步同時跑會把同一張卡各開一項（程式格二 12-06 重測）。"""

    def __enter__(self):
        if not _tlock.acquire(timeout=LOCK_WAIT):
            raise OSError("橋樑卡同步的鎖拿不到（同一程序）")
        try:
            self.f = open(STATE + ".lock", "a+b")
        except OSError:
            _tlock.release()
            raise
        end = time.monotonic() + LOCK_WAIT
        while True:
            try:
                self._lock(True)
                return self
            except OSError:
                if time.monotonic() > end:
                    self.f.close()
                    _tlock.release()
                    raise OSError("橋樑卡同步的鎖拿不到（別的程序拿著超過 %d 秒）" % LOCK_WAIT)
                time.sleep(0.02)

    def __exit__(self, *exc):
        try:
            self._lock(False)
        except OSError:
            pass
        self.f.close()
        _tlock.release()

    def _lock(self, on):
        if os.name == "nt":
            import msvcrt
            self.f.seek(0)
            msvcrt.locking(self.f.fileno(), msvcrt.LK_NBLCK if on else msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(self.f.fileno(), (fcntl.LOCK_EX | fcntl.LOCK_NB) if on else fcntl.LOCK_UN)


def _load():
    try:
        with open(STATE, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(d):
    tmp = STATE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, STATE)


def _data(project):
    import console_lib
    try:
        return console_lib.data_dir(project)
    except SystemExit:
        return None


def project_for(card):
    import console_config
    return str(console_config.get("pane_backend.cards_project", "") or card.get("project") or "").strip()


def _item_path(data, iid):
    return os.path.join(data, "items", iid + ".json")


def _read(p):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _new_item(data, card):
    from console_lib import DataLock, append_line, lead_line, new_id, now_ts, write_json
    kind = card.get("kind", "")
    who = card.get("pane_name") or card.get("from_name") or card.get("pane") or "某一格"
    # 標題只是給沒載入 v42 的地方（聊天那一行）看；畫面上由核對過的欄位重組（src/v42_bridgecard.js bcTitle）
    item = {"title": TITLE.get(kind, "〔橋樑〕%s") % who, "note": "", "created": now_ts(), "status": "open", "by": "橋樑",
            "type": "bridge", "bridge_uid": card["uid"], "bridge_kind": kind, "bridge_card": card.get("id", ""),
            "bridge_from": str(card.get("from", "")), "bridge_to": str(card.get("to", "")),
            "pane": card.get("pane", ""), "project_of_pane": card.get("project", ""), "text": str(card.get("text", ""))[:2400],
            "times": card.get("times", 1),
            "options": ["核准送出", "退回"] if kind == "越權" else ["知道了"]}
    # 不寫 context：「從誰傳給誰」由畫面用 bridge_from／bridge_to 組，這兩欄跟種類、內文一起交給橋樑核對（項目檔格子寫得到，沒核對的字不顯示成事實）
    with DataLock(data):
        os.makedirs(os.path.join(data, "items"), exist_ok=True)
        iid = new_id("i")
        while os.path.exists(_item_path(data, iid)):  # 同一毫秒開好幾項
            iid = iid[:-3] + "%03d" % ((int(iid[-3:]) + 1) % 1000)
        item["id"] = iid
        write_json(_item_path(data, iid), item)
        append_line(data, "chat.jsonl", lead_line(item["title"], kind="item", item=iid, name="橋樑"))
    return iid


def _close(data, iid, note):
    from console_lib import DataLock, now_ts, write_json
    with DataLock(data):
        p = _item_path(data, iid)
        it = _read(p)
        if not it or it.get("status") != "open":
            return False
        ts = now_ts()
        it.update(status="closed", closed_at=ts, closed_by="橋樑", closed_note=note, updated=ts)
        write_json(p, it)
    return True


def _update(data, iid, card):
    from console_lib import DataLock, now_ts, write_json
    with DataLock(data):
        p = _item_path(data, iid)
        it = _read(p)
        if not it or it.get("status") != "open" or it.get("times") == card.get("times", 1):
            return False
        it.update(text=str(card.get("text", ""))[:2400], times=card.get("times", 1), updated=now_ts())
        write_json(p, it)
    return True


def sync(log=print, cards=None):
    """跑一次同步；回 {"new": [...], "updated": [...], "closed": [...]}（項目 id）。cards 給了就不去讀橋樑（測試用）。"""
    import pane_backend
    if not pane_backend.on():   # 12-22：herdr 模式有搬過去的格也同步
        return {"new": [], "updated": [], "closed": [], "skip": "不是橋樑模式"}
    try:
        with _Locked():   # 讀卡也在鎖裡：拿著舊的卡清單晚進來的那一輪，會把別人剛開的項目當成「橋樑上已經沒有」收掉
            return _sync(log, pane_backend.bridge_cards() if cards is None else cards)
    except OSError as e:
        if not str(e).startswith("橋樑卡同步的鎖"):
            raise
        log("橋樑卡這一輪沒同步：%s" % e)
        return {"new": [], "updated": [], "closed": [], "skip": str(e)}


def _sync(log, cards):
    seen = _load()
    out = {"new": [], "updated": [], "closed": []}
    live = {c["uid"]: c for c in cards if isinstance(c, dict) and c.get("uid")}
    for uid, c in live.items():
        rec = seen.get(uid)
        if rec:
            data = _data(rec.get("project", ""))
            if not data:
                continue
            if c.get("state") in OPEN:
                if _update(data, rec["item"], c):
                    out["updated"].append(rec["item"])
            elif not rec.get("done"):
                by = c.get("by") or ""
                if _close(data, rec["item"], "橋樑那邊已處理：%s%s" % (DONE.get(c.get("state"), c.get("state")), "（%s）" % by if by else "")):
                    out["closed"].append(rec["item"])
                rec["done"] = True
            continue
        if c.get("state") not in OPEN:
            continue  # 橋樑頁上早就處理掉的卡不再開項目
        proj = project_for(c)
        data = _data(proj) if proj else None
        if not data:
            if not seen.get("_warned:" + proj):
                log("橋樑卡 %s 沒地方放：專案「%s」沒有控制台（中控台設定 pane_backend.cards_project 可指定）" % (c.get("id"), proj))
                seen["_warned:" + proj] = True
            continue
        iid = _new_item(data, c)
        seen[uid] = {"project": proj, "item": iid, "kind": c.get("kind", "")}
        out["new"].append(iid)
        log("橋樑卡 %s（%s）→ 待我處理 %s" % (c.get("id"), c.get("kind"), iid))
    for uid, rec in list(seen.items()):  # 橋樑上已經沒有的卡（橋樑重啟過）：還開著的項目收掉
        if uid.startswith("_") or uid in live or rec.get("done"):
            continue
        data = _data(rec.get("project", ""))
        if data and _close(data, rec["item"], "橋樑重啟過，這張卡已經不在橋樑上；要的話到橋樑頁看"):
            out["closed"].append(rec["item"])
        rec["done"] = True
    _save(seen)
    return out


if __name__ == "__main__":
    if "--once" in sys.argv:
        print(json.dumps(sync(), ensure_ascii=False))
    else:
        print(__doc__)
