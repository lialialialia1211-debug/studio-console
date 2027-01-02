"""叫醒：python listen\\watch_next.py <專案>。做法和說明都在上一層的 console_listen.py。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import console_listen as W  # noqa: E402

if __name__ == "__main__":
    W.L.utf8_stdout()
    if len(sys.argv) != 2:
        raise SystemExit("用法：python watch_next.py <專案>")
    W.wait_next(sys.argv[1])
