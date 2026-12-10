"""console_deliver.py 第 2 層的守門程式（12-05 總監：原文只會被原樣轉送進指定那一格，不可能被執行、不會送錯格）。

無頭 claude 只拿得到 SendMessage 一個工具（--restricted --tools SendMessage）；設定裡 SendMessage 是 ask（要核准），
這支程式掛在 PermissionRequest hook，是唯一能核准的。它只核准一次、只核准「收件人與內容跟中控台要送的原文一字不差」的那一次。
這支程式沒回、回空的、出錯、逾時、被拿掉，都等於沒人核准——無頭模式下就是擋下（12-05 實測四種都擋下，只有明確核准那次送到）。

用法（由 console_deliver.py 寫進 --settings 的 hooks）：python console_deliver_guard.py <這一輪的資料夾>
資料夾裡 expected.json = {"did": 這一筆的編號, "to": 收件人, "message": 要送的全文}；核准時寫 used.json = {"did": ...}（旁證，不是判定依據）。
"""
import json
import os
import sys


EVENT = ["PermissionRequest"]


def decide(decision, reason):
    if EVENT[0] == "PreToolUse":  # 舊的掛法（只能擋、不能保證）；留著讓舊設定也照樣擋
        out = {"hookEventName": "PreToolUse", "permissionDecision": decision, "permissionDecisionReason": reason}
    else:
        out = {"hookEventName": "PermissionRequest", "decision": {"behavior": decision} if decision == "allow" else {"behavior": "deny", "message": reason}}
    sys.stdout.write(json.dumps({"hookSpecificOutput": out}))
    sys.stdout.flush()
    sys.exit(0)


def main():
    run = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        ev = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        with open(os.path.join(run, "expected.json"), encoding="utf-8") as f:
            exp = json.load(f)
    except Exception:
        decide("deny", "relay guard could not read its input")
    if isinstance(ev, dict) and ev.get("hook_event_name") in ("PreToolUse", "PermissionRequest"):
        EVENT[0] = ev["hook_event_name"]
    if not isinstance(ev, dict) or ev.get("tool_name") != "SendMessage":
        decide("deny", "only SendMessage is allowed")
    ti = ev.get("tool_input") if isinstance(ev.get("tool_input"), dict) else {}
    to = ti.get("to") if "to" in ti else ti.get("recipient")
    if to != exp.get("to") or ti.get("recipient", to) != exp.get("to"):
        decide("deny", "recipient must be exactly %s" % exp.get("to"))
    if ti.get("message") != exp.get("message"):
        decide("deny", "message must be the exact original text, unchanged")
    lock = open(os.path.join(run, "guard.lock"), "a+b")
    try:
        if os.name == "nt":
            import msvcrt
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        try:
            with open(os.path.join(run, "used.json"), encoding="utf-8") as f:
                used = json.load(f).get("did")
        except (OSError, ValueError):
            used = None
        if used == exp.get("did"):
            decide("deny", "already sent once; never twice")
        tmp = os.path.join(run, "used.json.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"did": exp.get("did")}, f)
        os.replace(tmp, os.path.join(run, "used.json"))
    finally:
        try:
            lock.close()
        except OSError:
            pass
    decide("allow", "exact original text to the registered recipient")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        decide("deny", "relay guard error")
