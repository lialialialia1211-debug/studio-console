# 獨立跑工作頁：不需要中控台其他部分，也不需要 Herdr。
# 用法：python -I jobs_standalone.py [埠]     只聽本機 127.0.0.1，預設埠 8795。瀏覽器開印出來的網址。
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I 模式不會自動加入本資料夾
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import jobs_api, jobs_core, setup_api


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _go(self):
        if self.path in ("/", "/index.html"):
            self.send_response(302)
            self.send_header("Location", "/__jobs/page")
            self.send_header("Content-Length", "0")
            self.end_headers()
        elif not jobs_api.handle(self) and not setup_api.handle(self):
            self.send_error(404)

    do_GET = do_POST = do_HEAD = _go


def watch_parent(pid):
    """測試用：環境變數 JOBS_PARENT_PID 指定的行程（起本伺服器的測試）一不在，就把自己連同子行程整棵收掉。
    測試被中途砍掉時（例外處理來不及跑）也不會留下佔著埠的舊伺服器（12-04 第一格抓到過）。只收自己這一棵。"""
    import threading, time, subprocess

    def alive():
        if os.name != "nt":
            try:
                os.kill(pid, 0)  # 非 Windows 的 0 號訊號只檢查、不殺
                return True
            except OSError:
                return False
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION；Windows 不能用 os.kill(pid, 0)，那會真的結束它
        if not h:
            return False
        code = ctypes.c_ulong()
        ok = k.GetExitCodeProcess(h, ctypes.byref(code))
        k.CloseHandle(h)
        return bool(ok) and code.value == 259  # STILL_ACTIVE

    def loop():
        while alive():
            time.sleep(1)
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(os.getpid()), "/T", "/F"], capture_output=True)
        os._exit(0)

    threading.Thread(target=loop, daemon=True).start()


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    if (os.environ.get("JOBS_PARENT_PID") or "").isdigit():
        watch_parent(int(os.environ["JOBS_PARENT_PID"]))
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8795
    st = jobs_core.jobs_settings()
    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    srv.daemon_threads = True
    print("工作頁已開：http://127.0.0.1:%d" % port)
    print("第一次設定：http://127.0.0.1:%d/__setup/page" % port)
    print("資料存在：%s" % st["data_dir"])
    roots = jobs_core.current_roots(st)
    print("允許開工作的資料夾：%s" % ("、".join(roots) if roots else "還沒有，先到第一次設定頁加入專案資料夾"))
    print("Claude Code：%s" % (" ".join(st["claude"]) if st["claude"] else "找不到，請先安裝並登入"))
    print("這個視窗不要關；要結束按 Ctrl+C。", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
