"""一個專案只登記一次：<工作室>/projects/<代號>/project.json。其他清單照它補齊，每天比對，缺的寫在首頁。

  python project_registry.py              哪一案、哪份清單還缺（有缺回 1）
  python project_registry.py --apply      補上缺的（只加，不刪、不改別的欄位；改之前在旁邊留一份 .bak）

project.json 用到的欄位：
  code 代號、name 名稱（跟格子登記檔的 project 同名）、aliases 舊名、url_folder 網站上的資料夾（沒有就空字串）
  adult      是不是限定案。只有明寫 false 才當成不是；沒寫、寫壞都當成是（寧可多擋）
  private    原話不外顯（對話只給它自己的頁面）
  status     active 進行中、readonly 唯讀、archived 封存、not_on_console 不放中控台
  current    work 工作資料夾、public 給人看的資料夾
  backup_name 上傳備份時的資料夾名；adult 不是 false 的一律不上傳，寫了也沒用
  history    "daily" 表示每天自動存一次本機版本紀錄
要比對哪些清單，寫在設定檔的 project_registry：hands_off（別人管、只在指令列列出、不補也不上首頁的代號）、
notes（筆記登記檔）、labels、studio、gpu_names。沒寫的那份清單就不比。
"""
import json
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import console_config as _cfg  # noqa: E402
import console_lib as L  # noqa: E402

HOME_CONFIG = os.path.join(HERE, "home_config.json")
TIDY = os.path.join(HERE, "tidy_rules.json")


class Unreadable(ValueError):
    pass


def _load(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        raise Unreadable("%s 讀不懂：%s" % (path, e))


def projects_dir():
    root = _cfg.path("projects_dir", None)
    if not root:
        dev = _cfg.dev_root_or_none()
        root = os.path.join(_cfg.path("studio_root", dev or os.path.join(os.path.expanduser("~"), "Studio")), "projects")
    return root


def load_all(root=None):
    """[{…整理過的登記}]。有一份讀不懂就丟 Unreadable：寧可整件事停下來，也不要把那一案當成不存在。"""
    root, out = root or projects_dir(), []
    for code in sorted(os.listdir(root)) if os.path.isdir(root) else []:
        p = os.path.join(root, code, "project.json")
        if not os.path.isfile(p):
            continue
        d = _load(p)
        if not isinstance(d, dict) or not d.get("name"):
            raise Unreadable("%s 少了 name" % p)
        cur = d.get("current") if isinstance(d.get("current"), dict) else {}
        out.append({"code": code, "name": d["name"], "aliases": [str(x) for x in d.get("aliases") or []],
                    "url": str(d.get("url_folder") or "").strip("/\\"), "adult": d.get("adult") is not False,
                    "adult_set": isinstance(d.get("adult"), bool), "private": d.get("private") is True,
                    "status": d.get("status") or "active", "color": d.get("color") or "", "letters": d.get("letters") or "",
                    "work": cur.get("work") or "", "public": cur.get("public") or "",
                    "backup_name": str(d.get("backup_name") or ""), "daily": d.get("history") == "daily"})
    return out


def backup_sources(root=None):
    """可以上傳的專案：[(備份裡的資料夾名, 專案資料夾)]。備份程式用這一份，限定案不會進來。"""
    root = root or projects_dir()
    return [(p["backup_name"], os.path.join(root, p["code"])) for p in load_all(root) if p["backup_name"] and not p["adult"]]


def history_repos(root=None):
    root = root or projects_dir()
    return [os.path.join(root, p["code"]) for p in load_all(root) if p["daily"]]


def _under(path, base):
    a, b = (os.path.normcase(os.path.abspath(x)) for x in (path, base))
    return a == b or a.startswith(b + os.sep)


def _same(a, b):
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


class Lists:
    """要比的清單。每一份讀一次；改過的最後一起寫。"""

    def __init__(self, conf=None):
        c = conf if conf is not None else (_cfg.get("project_registry", {}) or {})
        self.off = set(c.get("hands_off") or [])
        site = L.remote_root()
        self.site = site
        self.path = {"site": os.path.join(site, L.CONSOLE_DIR, "projects.json"), "home": HOME_CONFIG, "tidy": TIDY,
                     "conf": getattr(_cfg, "CONFIG", ""), "labels": os.path.join(site, L.CONSOLE_DIR, "project_labels.json")}
        for k in ("notes", "studio", "gpu_names"):
            if c.get(k):
                self.path[k] = c[k]
        self.data = {k: _load(p) for k, p in self.path.items() if p and os.path.isfile(p)}
        self.dirty = set()

    def check(self, p):
        """這一案缺什麼：[(給人看的字, 補上的函式或 None)]。"""
        out, D = [], self.data
        names = [p["name"]] + p["aliases"]
        root = os.path.join(projects_dir(), p["code"])
        on = p["status"] in ("active", "readonly", "archived") and bool(p["url"])

        def miss(key, text, fn=None):
            def run():
                fn()
                self.dirty.add(key)
            out.append((text, run if fn else None))

        if not p["adult_set"]:
            miss("", "沒寫是不是限定案（先當成是）")
        if p["public"] and p["url"]:
            link = os.path.join(self.site, *p["url"].split("/"))
            if not os.path.isdir(link):
                miss("", "網站上沒有它的資料夾")
            elif not _same(link, p["public"]):
                miss("", "登記的公開資料夾跟網站指到的不一樣")
        if p["work"] and not os.path.isdir(p["work"]):
            miss("", "登記的工作資料夾不存在")
        row = next((x for x in D.get("site") or [] if isinstance(x, dict) and x.get("path") == p["url"]), None)
        if on and row is None:
            miss("", "中控台的專案清單")
        if row is not None and p["private"] and row.get("quote_private") is not True:
            miss("site", "原話不外顯的記號", lambda: row.update(quote_private=True))
        if on and "labels" in D and not any(n in D["labels"] for n in names + [p["url"], (row or {}).get("name")]):
            miss("labels", "畫面上的顯示名", (lambda: D["labels"].update({p["url"]: "%s %s" % (p["letters"], p["url"])})) if p["letters"] else None)
        h = D.get("home")
        if h is not None and p["status"] == "active" and on:
            if not any(x.get("console") == p["url"] or x.get("key") in names for x in h.get("projects") or []) and not set(names) & set(h.get("hide") or []):
                new = {"key": p["name"], "name": (row or {}).get("name") or p["name"], "role": "", "color": p["color"] or (row or {}).get("color") or "",
                       "console": p["url"]}
                if p["private"] or p["adult"]:
                    new["status_only"] = True
                miss("home", "首頁的專案列", lambda: h.setdefault("projects", []).append(new))
        c = D.get("conf")
        if c is not None and p["adult"] and p["url"]:
            g = c.setdefault("mods", {}).setdefault("gen", {}).setdefault("restricted_projects", [])
            if p["url"] not in g:
                miss("conf", "限定名單", lambda: g.append(p["url"]))
        t = D.get("tidy")
        if t is not None and p["work"]:
            if not any(x.get("to") and _under(x["to"], p["work"]) for x in t.get("projects") or []):
                miss("tidy", "檔案整理規則", lambda: t.setdefault("projects", []).append({"match": sorted(set(names)), "name": p["name"], "to": p["work"]}))
            if p["code"] not in (t.get("dir_names") or {}):
                miss("tidy", "整理清單的顯示名", lambda: t.setdefault("dir_names", {}).update({p["code"]: p["name"]}))
        n = D.get("notes")
        if n is not None:
            if not any((n.get("projects") or {}).get(x) == p["code"] for x in names):
                miss("notes", "筆記登記", lambda: n.setdefault("projects", {}).update({p["name"]: p["code"]}))
            sf = os.path.join(n.get("settings") or "", p["code"] + ".json")
            if n.get("settings") and not os.path.isfile(sf):
                book = os.path.join(os.path.dirname(n["settings"].rstrip("/\\")), p["code"]).replace("\\", "/")

                def note_file():
                    os.makedirs(book, exist_ok=True)
                    os.makedirs(n["settings"], exist_ok=True)
                    L.write_json(sf, {"autoMemoryDirectory": book})
                miss("", "筆記位置的設定檔", note_file)
        s = D.get("studio")
        if s is not None and p["url"] and p["public"] and p["url"] not in (s.get("moved_public") or {}):
            miss("studio", "工作室登記的公開資料夾", lambda: s.setdefault("moved_public", {}).update({p["url"]: p["public"]}))
        q = D.get("gpu_names")
        if q is not None and on and p["status"] == "active" and not {p["url"], *names} & (set(q) | set(map(str, q.values()))):
            miss("gpu_names", "算圖排隊的顯示名", lambda: q.update({p["url"]: p["name"]}))
        if p["daily"] and not os.path.isdir(os.path.join(root, ".git")):
            miss("", "本機版本紀錄還沒開")
        if p["status"] == "active" and not p["adult"] and not p["backup_name"]:
            miss("", "每日備份的名字")
        return out

    def save(self):
        done = []
        for k in sorted(self.dirty - {""}):
            path = self.path[k]
            shutil.copy2(path, path + ".bak_" + time.strftime("%Y%m%d_%H%M%S"))
            with open(path, "rb") as f:
                raw = f.read()
            text = json.dumps(self.data[k], ensure_ascii=False, indent=_indent(raw))
            if b"\r\n" in raw:
                text = text.replace("\n", "\r\n")
            tmp = path + ".tmp_reg"
            with open(tmp, "w", encoding="utf-8", newline="") as f:
                f.write(text + ("\r\n" if raw.endswith(b"\r\n") else "\n" if raw.endswith(b"\n") else ""))
            os.replace(tmp, path)
            done.append(path)
        self.dirty.clear()
        return done


def _indent(raw):
    for ln in raw.decode("utf-8-sig", "replace").splitlines()[1:]:
        n = len(ln) - len(ln.lstrip(" "))
        if n:
            return n
    return None


def missing(conf=None):
    """首頁用：[{"code","name","what":[…]}]，只列有缺的；hands_off 的不列。"""
    ls = Lists(conf)
    out = []
    for p in load_all():
        if p["code"] in ls.off:
            continue
        what = [t for t, _ in ls.check(p)]
        if what:
            row = next((x for x in ls.data.get("site") or [] if isinstance(x, dict) and x.get("path") == p["url"]), None)
            out.append({"code": p["code"], "name": (row or {}).get("name") or p["name"], "what": what})
    return out


def main():
    L.utf8_stdout()
    ls, left = Lists(), 0
    for p in load_all():
        off = p["code"] in ls.off
        for text, fn in ls.check(p):
            if "--apply" in sys.argv and fn and not off:
                fn()
                print("補上 %s：%s" % (p["code"], text))
            else:
                left += not off
                print("還缺 %s：%s%s" % (p["code"], text, "（別人管，不動）" if off else ""))
    for f in ls.save():
        print("改了", f)
    print("都齊了" if not left else "還缺 %d 項" % left)
    return 1 if left else 0


if __name__ == "__main__":
    sys.exit(main())
