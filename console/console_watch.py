"""console_watch.py <專案> [--no-receipt]

持續執行。本人每有一則新訊息（含舞台上按的每一下轉成的訊息），立刻在標準輸出印一行：
  [來源] 時間 [類型] 內容 (item=項目id)
系統寫給這格的提醒（工作 25 分鐘沒更新，工作單 16）另外印成：
  [系統提醒] 時間 內容（這不是本人說的話）
來源：cf = 經 Cloudflare 登入的本人本人；local = 從這台電腦 127.0.0.1 直連（沒有登入身分，可能是本機上任何程式）。
類型：對話／審圖／決定／文件／資產。啟動時不重印舊訊息。

不是固定間隔輪詢：用 Windows 的資料夾變更通知等 data\\ 有變動才讀（另有 0.25 秒的保底檢查）。
本人在對話裡貼圖時，行尾會附上「圖檔：<本機路徑>」（多張用；隔開），直接讀那個檔就看得到圖。
每讀到本人的新訊息就寫一筆回執 data\\read.json，本人頁面上那則訊息會從「已送達」變成「企劃已讀」。
加 --no-receipt 則只看不寫回執（例如觀察者視窗）。
執行期間每 30 秒把 data\alive.json 寫成 {"at": 現在時間}（任務監控據此判斷主企劃視窗在不在線，超過 2 分鐘沒更新就算離線）；
alive.json 很小、不經過 chat.jsonl，也不列入伺服器的變更判斷，所以不會觸發頁面更新。觀察者視窗（--no-receipt）不寫。
"""
import argparse
import json
import os
import re
import sys
import time

from console_lib import DataLock, data_dir, local_path, now_ts, utf8_stdout, write_json
from console_config import owner_name as _owner  # 12-04 C4：本人的稱呼讀設定

KINDS = {"chat": "對話", "review": "審圖", "decide": "決定", "doc": "文件", "asset": "資產"}
FALLBACK_MS = 250
ALIVE_EVERY = 30  # 秒
# 12-05 盤點第 1 件：alive.json 順便寫是哪一格在監看（Herdr 的格子編號，不是秘密），頁面才知道主企劃是哪一格、它的額度用完沒
PANE = os.environ.get("HERDR_PANE_ID", "") if re.match(r"^[\w:.-]{1,40}$", os.environ.get("HERDR_PANE_ID", "")) else ""


def _me():
    """12-05 喚醒（總監派）：alive.json 順便記下是哪一個 Claude 對話在監看——對話編號、Claude 的 pid、帳號設定資料夾、工作資料夾。
    監看斷了以後，中控台的 console_deliver.py 靠這幾樣把本人的話直接送進那一格（開著用本機傳話，關了用續接）。
    只記這四樣加上監看自己的 pid；本機傳話的令牌（CLAUDE_CODE_MESSAGING_TOKEN）不記。
    這些只是線索：中控台會拿 watch_pid 去看這支行程本身（命令列、環境、往上的 Claude 行程）核對過才採信，別格改寫這個檔騙不了。"""
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    if not re.match(r"^[0-9a-fA-F-]{36}$", sid):
        return {}
    me = {"session": sid, "watch_pid": os.getpid()}
    try:
        pid = int(os.environ.get("CLAUDE_PID", ""))
        me["claude_pid"] = pid
    except ValueError:
        pid = None
    cfg = os.environ.get("CLAUDE_CONFIG_DIR", "")
    if cfg:
        me["config_dir"] = cfg
    if pid:
        try:
            with open(os.path.join(cfg or os.path.join(os.path.expanduser("~"), ".claude"), "sessions", "%d.json" % pid), encoding="utf-8") as f:
                s = json.load(f)
            if s.get("sessionId") == sid and isinstance(s.get("cwd"), str):
                me["cwd"] = s["cwd"]
        except (OSError, ValueError):
            pass
    return me


ME = _me()
HANDLED = ("sent", "sending", "unsure")  # 中控台已經轉送、正在轉送、或送到一半不確定的（跟 console_deliver.DONE_STATES 同一份）


def handled(data):
    """deliver.json 裡中控台處理過的那幾則（鍵＝chat.jsonl 那一行結尾的位元組位置）。監看恢復時不再印，那一格不會收到兩次。"""
    try:
        with open(os.path.join(data, "deliver.json"), encoding="utf-8-sig") as f:
            items = json.load(f).get("items") or {}
        return {int(k) for k, x in items.items() if isinstance(x, dict) and x.get("state") in HANDLED and str(k).isdigit()}
    except (OSError, ValueError, AttributeError):
        return set()


class DirWaiter:
    """wait() returns when something in the folder changed, or after FALLBACK_MS at the latest."""

    def __init__(self, folder):
        self.h = None
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes
            k = ctypes.WinDLL("kernel32", use_last_error=True)
            k.FindFirstChangeNotificationW.restype = wintypes.HANDLE
            k.FindFirstChangeNotificationW.argtypes = [wintypes.LPCWSTR, wintypes.BOOL, wintypes.DWORD]
            k.FindNextChangeNotification.argtypes = [wintypes.HANDLE]
            k.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
            k.WaitForSingleObject.restype = wintypes.DWORD
            h = k.FindFirstChangeNotificationW(folder, False, 0x1 | 0x8 | 0x10)  # file name | size | last write
            if h and h != wintypes.HANDLE(-1).value:
                self.h, self.k = h, k

    def wait(self):
        if self.h is None:
            time.sleep(0.1)
            return
        if self.k.WaitForSingleObject(self.h, FALLBACK_MS) == 0:
            self.k.FindNextChangeNotification(self.h)


SINGLE_MSG = "[監看已在跑] 這個專案已經有一份監看在跑，這一份不再多掛，直接結束。"


def single_lock(data):
    """12-06 總監監看不掉（--single）：data\\.watch.lock 的獨佔鎖，整支監看活著時一直拿著；拿不到＝已經有一份在跑，回 None。
    行程結束（含被系統停掉）時 Windows 自動放掉鎖，不會卡住下一份。"""
    f = open(os.path.join(data, ".watch.lock"), "a+b")
    try:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return f
    except OSError:
        f.close()
        return None


def _parent_probe():
    """回一個函式：呼叫時回 True 表示啟動這支監看的父行程還在（pid 加啟動時間比對，pid 被重用也看得出來）。
    --single 用：外層（watch_once.py）被系統停掉時，留下來的監看會拿著鎖、寫回執卻沒人看，所以父行程不在就跟著結束。"""
    ppid = os.getppid()
    try:
        import psutil
        # 不只直接的父行程：往上看到 Claude 為止（不含 Claude 本身、最多 4 層），中間夾了 py.exe、cmd /c 之類的轉手程式時，
        # 最外層（watch_once.py）被停掉也看得到（12-06 程式格二重測發現）。任何一層不在了就算外層不在。
        chain, p = [], psutil.Process(os.getpid())
        for _ in range(4):
            p = p.parent()
            if p is None or p.name().lower().startswith("claude"):
                break
            chain.append((p.pid, p.create_time()))
        if not chain:
            chain = [(ppid, psutil.Process(ppid).create_time())]

        def alive():
            for pid, created in chain:
                try:
                    q = psutil.Process(pid)
                    if not q.is_running() or abs(q.create_time() - created) > 1.0:
                        return False
                except psutil.NoSuchProcess:
                    return False
                except Exception:
                    pass  # 看不準就當還在（不因讀不到而自己結束）
            return True
        return alive
    except Exception:
        pass
    if os.name != "nt":
        return lambda: os.getppid() == ppid
    import ctypes
    k = ctypes.windll.kernel32
    k.OpenProcess.restype = ctypes.c_void_p

    def alive():
        h = k.OpenProcess(0x1000, False, ppid)
        if not h:
            return False
        code = ctypes.c_ulong()
        ok = k.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code))
        k.CloseHandle(ctypes.c_void_p(h))
        return not ok or code.value == 259
    return alive


def auth_tag(r):
    """行首的身分標記（12-07 總監）：auth＝cf 時看 cf_sig——ok 印 [cf]；fail 印 [cf?未驗]（帶本人信箱但這次的 Cloudflare 憑證沒驗過，
    不能當成本人的話）；沒有 cf_sig 欄的是 12-07 修正前的舊行，照舊印 [cf]。auth＝local 印 [local]；沒有 auth 印 [?]。"""
    auth = r.get("auth") or "?"
    if auth == "cf" and "cf_sig" in r and r.get("cf_sig") != "ok":
        return "cf?未驗"
    return auth


def main():
    utf8_stdout()
    ap = argparse.ArgumentParser(description="監看本人在控制台的新訊息")
    ap.add_argument("project")
    ap.add_argument("--no-receipt", action="store_true", help="不寫「企劃已讀」回執")
    ap.add_argument("--interval", type=float, default=None, help=argparse.SUPPRESS)  # v1 參數，已不使用
    ap.add_argument("--resume", action="store_true", help="從上次寫回執的位置接著讀（重掛時補印中間漏掉的本人訊息）")
    ap.add_argument("--single", action="store_true",
                    help="同一個專案只准一份監看：已經有一份在跑就印一行直接結束；啟動它的父行程不在了就跟著結束")
    a = ap.parse_args()
    data = data_dir(a.project)
    lock, parent_alive, parent_next = None, None, 0.0
    if a.single:
        lock = single_lock(data)
        if lock is None:
            print(SINGLE_MSG, flush=True)
            return
        parent_alive = _parent_probe()
    path = os.path.join(data, "chat.jsonl")
    try:
        offset = os.path.getsize(path)
    except OSError:
        offset = 0
    if a.resume:  # 12-02：重掛時不要漏掉沒人在看的那段
        try:
            with open(os.path.join(data, "read.json"), encoding="utf-8") as f:
                last = json.load(f).get("offset")
            if isinstance(last, int) and 0 <= last <= offset:
                offset = last
        except (OSError, ValueError):
            pass
    waiter = DirWaiter(data)
    alive_next = 0.0
    sys.stderr.write("監看中：%s（從現在起的新訊息；%s）\n" % (path, "資料夾變更通知" if waiter.h else "0.1 秒輪詢"))
    sys.stderr.flush()
    try:
        while True:
            waiter.wait()
            if parent_alive is not None and time.monotonic() >= parent_next:  # --single：每 5 秒看一次父行程
                parent_next = time.monotonic() + 5
                if not parent_alive():
                    break
            if not a.no_receipt and time.monotonic() >= alive_next:  # 存活訊號：每 30 秒一次，其餘時間不碰檔案
                alive_next = time.monotonic() + ALIVE_EVERY
                try:
                    with DataLock(data, timeout=1.0):
                        write_json(os.path.join(data, "alive.json"), dict({"at": now_ts()}, **({"pane": PANE} if PANE else {}), **ME))
                except OSError:
                    pass
            try:
                size = os.path.getsize(path)
                if size < offset:  # the log was cleared
                    offset = 0
                if size == offset:
                    continue
                with open(path, "rb") as f:
                    f.seek(offset)
                    buf = f.read()
            except OSError:
                continue
            end = buf.rfind(b"\n") + 1  # only complete lines
            if not end:
                continue
            start = offset
            offset += end
            seen = False
            skip = handled(data) if b'"boss"' in buf[:end] else set()
            pos = start
            for ln in buf[:end].split(b"\n"):
                pos += len(ln) + 1  # 這一行結尾的位元組位置（跟 deliver.json 的鍵、頁面的 m._o 同一個數）
                try:
                    r = json.loads(ln.decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    continue
                if isinstance(r, dict) and r.get("from") == "system":  # 工作單 16：系統提醒，跟本人的話分開印
                    seen = True
                    at = str(r.get("at", ""))[:19].replace("T", " ")
                    text = " / ".join(s.strip() for s in str(r.get("text", "")).splitlines() if s.strip())
                    print("[系統提醒] %s %s（這不是 %s 說的話）" % (at, text, _owner()), flush=True)
                    continue
                if not isinstance(r, dict) or r.get("from") != "boss":
                    continue
                seen = True
                at = str(r.get("at", ""))[:19].replace("T", " ")
                if pos in skip:  # 12-05 喚醒：監看斷著時中控台已經直接送進來（或送到一半），不再印第二次
                    print("[中控台已轉送] %s 這一則監看斷著時中控台已經直接送進這一格（或送到一半不確定），不重印；不確定的請看中控台" % at, flush=True)
                    continue
                text = " / ".join(s.strip() for s in str(r.get("text", "")).splitlines() if s.strip())
                tail = " (item=%s)" % r["item"] if r.get("item") else ""
                fb = r.get("data") if isinstance(r.get("data"), dict) and r["data"].get("fb") else None
                if fb:  # 工作單 14 的「交給主企劃」：本人本人按的，但通知全文是系統代寫的；分清哪一段是本人自己打的字
                    own = str(fb.get("note") or "").strip()
                    text = ("〔" + _owner() + " 本人按了「%s」；以下通知是系統代寫的，" + _owner() + " 自己打的字%s〕%s") % (
                        "交給主企劃" if fb.get("op") == "hand" else "收回", "只有：「%s」" % own if own else "：沒有", text)
                if isinstance(r.get("reply"), dict):  # 本人引用了某一則來回覆
                    text = "（回覆 %s：%s）%s" % (r["reply"].get("who", ""), " ".join(str(r["reply"].get("text", "")).split())[:60], text)
                dd = r.get("data") if isinstance(r.get("data"), dict) else {}
                if dd.get("op") == "send_to_lead" and isinstance(dd.get("detail"), str):  # 模組交辦：對話只一行，完整指令在這裡
                    text += "　給主企劃的指令：" + " / ".join(s.strip() for s in dd["detail"].splitlines() if s.strip())
                imgs = [local_path(u) or u for u in (r.get("images") or [])]
                if imgs:  # 本人貼的圖：本機路徑，直接用讀檔工具打開看
                    text = (text or "（只有圖）") + "　圖檔：" + "；".join(imgs)
                print("[%s] %s [%s] %s%s" % (auth_tag(r), at, KINDS.get(r.get("kind"), r.get("kind") or "對話"),
                                             text, tail), flush=True)
            if seen and not a.no_receipt:
                try:
                    with DataLock(data, timeout=2.0):
                        write_json(os.path.join(data, "read.json"), {"offset": offset, "at": now_ts()})
                except OSError:
                    pass
    except KeyboardInterrupt:
        pass
    finally:
        if lock is not None:
            lock.close()


if __name__ == "__main__":
    main()
