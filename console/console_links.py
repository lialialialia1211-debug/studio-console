"""資產庫與規格書連到遊戲程式庫（開工清單 B5 的資料端，工作單 10；12-04 程式格二）。

  python console_links.py <專案>            算一次，寫 <專案>\\控制台\\data\\links.json
  python console_links.py <專案> --print    另外印統計
  python console_links.py <專案> --if-stale 有新出版的試玩版、或上次算完超過 24 小時才重跑（給定時呼叫用）
  python console_links.py <專案> --repo 路徑 指定遊戲程式庫（測試用；平常取 home_config.json）

只讀遊戲程式庫（git ls-files、git log），不改它；只寫中控台自己的 data 資料夾（links.json 與快取 links_cache.json）。
遊戲程式庫的位置取 home_config.json 裡 console 等於這個專案的那一筆的 repo。

一、定稿圖用在哪裡（資產庫狀態是 定稿 或 使用中 的每一筆，取目前版本的圖）
  1. 找遊戲裡同一張圖：先比內容雜湊（how=雜湊，把握度 確定）；沒中再比縮圖指紋 dHash，
     差 0～4 位（how=指紋，把握度 高）、5～10 位（把握度 中）；超過 10 位當作對不到。
     只比 src\\ 與 public\\ 底下有進版本的圖，封存資料夾不算。
  2. 找引用那張圖的程式：程式裡寫了那個檔的路徑（how=寫明路徑，把握度 確定），
     或用 import.meta.glob 整個資料夾載入、規則涵蓋那個檔（how=資料夾載入，把握度 高）。
  3. 用途寫 Steam、商店頁的資產標「不在遊戲裡（商店頁素材）」，不去比。
  4. 雜湊與指紋都對不到時，看專案自訂對照（<專案>\\控制台\\data\\links_rules.json，專案資料、不寫死在程式；沒有這個檔＝跟以前一樣）：
     map 對到遊戲裡的檔（how=專案對照規則，把握度 高；有寫張數時要剛好相同）、
     status 標「尚未使用」或「不進遊戲」（unused_assets、not_in_game_assets）、
     keep_unmatched 是把握度低、刻意維持對不到的（附原因）。
  對不到的列在 unmatched_assets，不猜。

二、規格的實作提交（docs.json 的每一份文件）
  從文件內容抓條目編號（例：END-25；同一前綴在全部文件裡至少 3 個不同編號才算，排除 UTF-8 這類）。
  每個編號找兩種提交：
  a. 編號寫在提交說明裡（how=編號在提交說明，把握度 高）
  b. 第一次把編號寫進程式碼的提交（how=編號第一次出現在程式碼，把握度 中：可能是後來搬動程式時才寫進去）
  另外，提交說明裡直接寫了文件檔名的，記在文件層（how=提交說明寫了文件檔名，把握度 高）。
  沒有任何編號的文件標「不適用（文件裡沒有條目編號）」。標題關鍵字太容易誤中，不用。
"""
import argparse
import fnmatch
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from console_lib import DataLock, data_dir, now_ts, project_dir, utf8_stdout, write_json  # noqa: E402

IMG = (".png", ".webp", ".jpg", ".jpeg")
CODE = (".ts", ".tsx", ".js", ".mjs", ".vue", ".css", ".html")
ID_RE = re.compile(r"\b([A-Z]{2,5})-(\d{1,3})\b")
NOT_IDS = {"UTF", "SHA", "ISO", "RFC", "MP", "HTTP", "TLS", "AES", "RGB", "ECMA", "CSS", "HTML", "ES", "PNG", "API"}
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
SHOP = re.compile(r"steam|商店", re.I)


def git(repo, *args):
    r = subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True, encoding="utf-8",
                       errors="replace", creationflags=NOWIN)
    if r.returncode != 0:
        sys.exit("git %s 失敗：%s" % (args[0], r.stderr.strip()[:200]))
    return r.stdout


def repo_of(project):
    with io.open(os.path.join(HERE, "home_config.json"), encoding="utf-8") as f:
        for p in json.load(f).get("projects", []):
            if p.get("console") == project and p.get("repo"):
                return p["repo"]
    sys.exit("home_config.json 裡沒有 console 是「%s」且有 repo 的專案" % project)


# ---------------- 圖 ----------------
def dhash(path):
    from PIL import Image
    try:
        with Image.open(path) as im:
            px = list(im.convert("L").resize((17, 16)).getdata())
    except Exception:  # noqa: BLE001 壞圖或不支援的格式就當沒有指紋
        return None
    return sum(1 << i for i in range(256) if px[(i // 16) * 17 + i % 16] > px[(i // 16) * 17 + i % 16 + 1])


def fingerprint(path, cache):
    st = os.stat(path)
    key = "%s|%d|%d" % (path, st.st_size, int(st.st_mtime))
    if key not in cache:
        with open(path, "rb") as f:
            sha = hashlib.sha1(f.read()).hexdigest()
        d = dhash(path)
        cache[key] = [sha, None if d is None else "%064x" % d]
    sha, d = cache[key]
    return sha, (None if d is None else int(d, 16))


def glob_to_re(pat):
    """vite 的 glob（**、*、{a,b}）轉成正規式，比對 repo 相對路徑（/ 分隔）。"""
    out, i = "", 0
    while i < len(pat):
        c = pat[i]
        if pat.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif pat.startswith("**", i):
            out, i = out + ".*", i + 2
        elif c == "*":
            out, i = out + "[^/]*", i + 1
        elif c == "{":
            j = pat.index("}", i)
            out, i = out + "(?:" + "|".join(re.escape(x) for x in pat[i + 1:j].split(",")) + ")", j + 1
        else:
            out, i = out + re.escape(c), i + 1
    return re.compile(out + r"\Z")


GLOB_CALL = re.compile(r"import\.meta\.glob(?:<[^>]*>)?\(\s*(\[[^\]]*\]|'[^']*'|\"[^\"]*\")")
STR = re.compile(r"'([^']*)'|\"([^\"]*)\"")


def code_index(repo, files):
    """(glob 規則清單 [(regex, 檔, 行)], 每個程式檔的內容)"""
    globs, texts = [], {}
    for f in files:
        if not f.endswith(CODE):
            continue
        try:
            t = io.open(os.path.join(repo, f), encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        texts[f] = t
        base = os.path.dirname(f)
        for m in GLOB_CALL.finditer(t):
            line = t.count("\n", 0, m.start()) + 1
            for s in STR.finditer(m.group(1)):
                pat = s.group(1) if s.group(1) is not None else s.group(2)
                if pat.startswith("!"):
                    continue
                full = os.path.normpath(os.path.join(base, pat)).replace("\\", "/") if pat.startswith(".") else pat.lstrip("/")
                globs.append((glob_to_re(full), f, line))
    return globs, texts


def refs_of(game_file, globs, texts):
    out = []
    name = os.path.basename(game_file)
    for f, t in texts.items():
        start = 0
        while True:
            k = t.find(name, start)
            if k < 0:
                break
            start = k + len(name)
            j = k
            while j > 0 and (t[j - 1].isalnum() or t[j - 1] in "./_-@"):
                j -= 1
            token = t[j:k + len(name)]
            if token.startswith("."):
                target = os.path.normpath(os.path.join(os.path.dirname(f), token)).replace("\\", "/")
            else:
                target = token.lstrip("/")
            if target and (game_file == target or game_file.endswith("/" + target)) and "/" in target:
                out.append({"file": f, "line": t.count("\n", 0, k) + 1, "how": "寫明路徑", "conf": "確定"})
    for rx, f, line in globs:
        if rx.match(game_file):
            out.append({"file": f, "line": line, "how": "資料夾載入", "conf": "高"})
    seen, uniq = set(), []
    for r in sorted(out, key=lambda r: (r["file"], r["line"])):
        if (r["file"], r["line"]) not in seen:
            seen.add((r["file"], r["line"]))
            uniq.append(r)
    return uniq


def load_rules(data):
    """專案自訂對照 links_rules.json；沒有這個檔回空的。格式說明在檔案開頭的 _說明。"""
    try:
        with io.open(os.path.join(data, "links_rules.json"), encoding="utf-8") as f:
            r = json.load(f)
    except OSError:
        return {}
    except ValueError as e:
        sys.exit("links_rules.json 格式不對：%s" % e)
    if not isinstance(r, dict):
        sys.exit("links_rules.json 要是一個物件")
    for k in ("map", "status", "keep_unmatched"):
        if not isinstance(r.get(k, {}), dict):
            sys.exit("links_rules.json 的 %s 要是物件（資產 id → 內容）" % k)
    for aid, s in r.get("status", {}).items():
        if not isinstance(s, dict) or s.get("state") not in ("尚未使用", "不進遊戲"):
            sys.exit("links_rules.json 的 status.%s.state 只能是「尚未使用」或「不進遊戲」" % aid)
    for aid, m in r.get("map", {}).items():
        if not isinstance(m, dict) or not isinstance(m.get("files"), list) or not m["files"]:
            sys.exit("links_rules.json 的 map.%s 要有 files 清單" % aid)
    return r


def rule_hits(rule, files):
    """map 的一筆 → (遊戲裡對到的檔, 對不到的原因)。"""
    rxs = [glob_to_re(p.replace("\\", "/").lstrip("/")) for p in rule["files"]]
    got = sorted(g for g in files if g.lower().endswith(IMG) and any(rx.match(g) for rx in rxs))
    if not got:
        return [], "專案對照規則寫的檔在遊戲程式庫裡都找不到"
    n = rule.get("count")
    if isinstance(n, int) and len(got) != n:
        return [], "專案對照規則對到 %d 個檔，跟寫的 %d 張不符" % (len(got), n)
    return got, ""


def bare_refs(game_file, ref_files, texts):
    """規則的 ref_files：這些程式只寫檔名（不帶路徑，例如 'mage_whole.webp'），在裡面找加引號的檔名。"""
    out, name = [], os.path.basename(game_file)
    for f in ref_files:
        t = texts.get(str(f).replace("\\", "/").lstrip("/"), "")
        for m in re.finditer(r"""['"`]%s['"`]""" % re.escape(name), t):
            out.append({"file": f, "line": t.count("\n", 0, m.start()) + 1, "how": "規則指定的程式寫了檔名", "conf": "中"})
    return out


def link_assets(project, repo, files, cache):
    site_root = os.path.dirname(project_dir(project))
    with io.open(os.path.join(data_dir(project), "assets.json"), encoding="utf-8") as f:
        assets = json.load(f)
    imgs = [f for f in files if f.lower().endswith(IMG) and f.split("/")[0] in ("src", "public")]
    by_sha, by_d = {}, []
    for g in imgs:
        p = os.path.join(repo, g)
        if not os.path.isfile(p):
            continue
        sha, d = fingerprint(p, cache)
        by_sha.setdefault(sha, []).append(g)
        if d is not None:
            by_d.append((d, g))
    globs, texts = code_index(repo, files)
    rules = load_rules(data_dir(project))
    rmap, rstat, rkeep = rules.get("map", {}), rules.get("status", {}), rules.get("keep_unmatched", {})
    linked, shop, unmatched, nofile, unused, notgame = {}, [], [], [], [], []
    seen = set()
    for a in assets:
        if a.get("status") not in ("定稿", "使用中"):
            continue
        seen.add(a["id"])
        head = {"id": a["id"], "title": a.get("title", ""), "cat": a.get("cat", ""), "used_in": a.get("used_in", "")}
        if SHOP.search(a.get("used_in", "") + " " + a.get("cat", "")):
            shop.append(head)
            continue
        cur = next((v for v in a.get("versions", []) if v.get("current")), None)
        src = (cur or {}).get("src") or a.get("src") or ""
        p = os.path.join(site_root, *src.strip("/").split("/")) if src else ""
        if not p or not os.path.isfile(p):
            nofile.append(dict(head, why="資產庫的圖檔不在"))
            continue
        sha, d = fingerprint(p, cache)
        hits = [{"game_file": g, "how": "雜湊", "conf": "確定"} for g in by_sha.get(sha, [])]
        if not hits and d is not None:
            best = sorted((bin(d ^ x).count("1"), g) for x, g in by_d)
            if best and best[0][0] <= 10:
                top = best[0][0]
                hits = [{"game_file": g, "how": "指紋", "conf": "高" if dist <= 4 else "中", "diff_bits": dist}
                        for dist, g in best if dist == top]
        if not hits:
            aid = a["id"]
            if aid in rkeep:
                unmatched.append(dict(head, why=str(rkeep[aid]), low_conf=True))
                continue
            if aid in rstat:
                st = rstat[aid]
                (unused if st["state"] == "尚未使用" else notgame).append(dict(head, state=st["state"], why=str(st.get("note", ""))))
                continue
            if aid in rmap:
                got, why = rule_hits(rmap[aid], files)
                if not got:
                    unmatched.append(dict(head, why=why))
                    continue
                hits = [{"game_file": g, "how": "專案對照規則", "conf": "高", "rule": rmap[aid].get("rule")} for g in got]
            else:
                unmatched.append(dict(head, why="遊戲程式庫裡找不到同一張或很像的圖"))
                continue
        for h in hits:
            h["refs"] = refs_of(h["game_file"], globs, texts)
            if h["how"] == "專案對照規則":
                h["refs"] += bare_refs(h["game_file"], rmap[a["id"]].get("ref_files") or [], texts)
        linked[a["id"]] = dict(head, matches=hits, has_ref=any(h["refs"] for h in hits))
        if hits and hits[0]["how"] == "專案對照規則" and rmap[a["id"]].get("note"):
            linked[a["id"]]["rule_note"] = str(rmap[a["id"]]["note"])
    unknown = sorted(x for k in ("map", "status", "keep_unmatched") for x in rules.get(k, {}) if x not in seen)
    return {"linked": linked, "shop_assets": shop, "unmatched_assets": unmatched, "missing_file": nofile,
            "unused_assets": unused, "not_in_game_assets": notgame, "game_images": len(imgs),
            "rules": {"used": bool(rules), "source": str(rules.get("source", "")), "rules": rules.get("rules", []),
                      "unknown_ids": unknown}}


# ---------------- 規格 ----------------
def doc_text(project, url):
    if url.startswith("/"):
        p = os.path.join(os.path.dirname(project_dir(project)), *url.strip("/").split("/"))
    else:
        p = os.path.join(project_dir(project), *url.split("/"))
    try:
        t = io.open(p, encoding="utf-8", errors="replace").read()
    except OSError:
        return None
    return re.sub(r"<[^>]+>", " ", t) if p.lower().endswith((".html", ".htm")) else t


def link_specs(project, repo):
    with io.open(os.path.join(data_dir(project), "docs.json"), encoding="utf-8") as f:
        docs = json.load(f)
    texts = {d["url"]: doc_text(project, d["url"]) for d in docs}
    per_doc_ids, prefix_ids = {}, {}
    for url, t in texts.items():
        ids = set()
        for m in ID_RE.finditer(t or ""):
            if m.group(1) not in NOT_IDS:
                ids.add(m.group(0))
                prefix_ids.setdefault(m.group(1), set()).add(m.group(0))
        per_doc_ids[url] = ids
    ok_prefix = {k for k, v in prefix_ids.items() if len(v) >= 3}
    # 提交說明
    commits, in_msg = {}, {}
    raw = git(repo, "log", "--format=%x1e%h%x1f%ad%x1f%s%x1f%b", "--date=short")
    for rec in raw.split("\x1e"):
        if not rec.strip():
            continue
        h, date, subj, body = (rec.split("\x1f") + ["", "", "", ""])[:4]
        commits[h] = {"date": date, "subject": subj.strip()[:120]}
        for m in ID_RE.finditer(subj + "\n" + body):
            in_msg.setdefault(m.group(0), []).append(h)
    # 第一次寫進程式碼
    first_code = {}
    cur = None
    diff = git(repo, "log", "--reverse", "--no-color", "-U0", "--format=@@C %h", "-p", "--",
               ":(glob)src/**/*.ts", ":(glob)src/**/*.tsx", ":(glob)src/**/*.vue", ":(glob)src/**/*.js")
    for line in diff.splitlines():
        if line.startswith("@@C "):
            cur = line[4:].strip()
        elif line.startswith("+") and not line.startswith("+++") and cur:
            for m in ID_RE.finditer(line):
                first_code.setdefault(m.group(0), cur)
    out, used = [], set()
    for d in docs:
        url, ids = d["url"], sorted(i for i in per_doc_ids[d["url"]] if i.split("-")[0] in ok_prefix)
        fname = os.path.splitext(os.path.basename(url))[0]
        by_name = sorted({h for h, c in commits.items() if fname and len(fname) >= 3 and fname in c["subject"]})
        entry = {"title": d.get("title", ""), "url": url}
        if texts[url] is None:
            entry.update(state="文件檔不在", ids_total=0, ids_linked=0)
            out.append(entry)
            continue
        items, unlinked = [], []
        for i in ids:
            links = [{"commit": h, "how": "編號在提交說明", "conf": "高"} for h in sorted(set(in_msg.get(i, [])), key=lambda h: (commits[h]["date"], h), reverse=True)]
            fc = first_code.get(i)
            if fc and fc in commits and fc not in {x["commit"] for x in links}:
                links.append({"commit": fc, "how": "編號第一次出現在程式碼", "conf": "中"})
            if links:
                items.append({"id": i, "commits": links})
                used.update(x["commit"] for x in links)
            else:
                unlinked.append(i)
        doc_links = [{"commit": h, "how": "提交說明寫了文件檔名", "conf": "高"} for h in by_name]
        used.update(by_name)
        if not ids and not doc_links:
            entry.update(state="不適用（文件裡沒有條目編號）", ids_total=0, ids_linked=0)
        else:
            entry.update(state="有連到" if items or doc_links else "對不到", ids_total=len(ids), ids_linked=len(items),
                         by_id=items, unlinked_ids=unlinked, by_doc_name=doc_links)
        out.append(entry)
    return out, {h: commits[h] for h in sorted(used)}


def latest_build(project):
    """最新出版的試玩版（<專案>\試玩\版本\<名>\version.json 修改時間最新的那個名字）；沒有就回空字串。"""
    vdir = os.path.join(project_dir(project), "試玩", "版本")
    try:
        names = [n for n in os.listdir(vdir) if os.path.isfile(os.path.join(vdir, n, "version.json"))]
    except OSError:
        return ""
    return max(names, key=lambda n: os.path.getmtime(os.path.join(vdir, n, "version.json")), default="")


def stale(data, build, max_age=24 * 3600):
    """links.json 不在、壞掉、出版過新的試玩版、或算完超過 max_age 秒，就要重跑。"""
    try:
        with io.open(os.path.join(data, "links.json"), encoding="utf-8") as f:
            old = json.load(f)
        from datetime import datetime
        age = (datetime.now().astimezone() - datetime.fromisoformat(old["generated"])).total_seconds()
    except (OSError, ValueError, KeyError, TypeError):
        return True
    return old.get("build_seen") != build or age > max_age


def main():
    utf8_stdout()
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--print", action="store_true")
    ap.add_argument("--repo", default="")
    ap.add_argument("--if-stale", action="store_true",
                    help="有新出版的試玩版、或上次算完超過 24 小時才重跑；否則什麼都不做（給定時呼叫用，平常幾乎不花時間）")
    a = ap.parse_args()
    t0 = time.time()
    repo = a.repo or repo_of(a.project)
    data = data_dir(a.project)
    build = latest_build(a.project)
    if a.if_stale and not stale(data, build):
        print("不用重跑：沒有新出版的試玩版，上次算完不到 24 小時")
        return
    cache_path = os.path.join(data, "links_cache.json")
    try:
        cache = json.load(io.open(cache_path, encoding="utf-8"))
    except (OSError, ValueError):
        cache = {}
    files = git(repo, "ls-files").splitlines()
    assets = link_assets(a.project, repo, files, cache)
    specs, commits = link_specs(a.project, repo)
    head = git(repo, "rev-parse", "--short", "HEAD").strip()
    n_link = len(assets["linked"])
    n_ref = sum(1 for x in assets["linked"].values() if x["has_ref"])
    spec_docs = [s for s in specs if s.get("ids_total") or s.get("by_doc_name")]
    stats = {
        "assets_checked": n_link + len(assets["unmatched_assets"]) + len(assets["unused_assets"]) + len(assets["not_in_game_assets"]),
        "assets_unused": len(assets["unused_assets"]),
        "assets_not_in_game": len(assets["not_in_game_assets"]),
        "assets_by_rule": sum(1 for x in assets["linked"].values() if x["matches"][0]["how"] == "專案對照規則"),
        "assets_linked": n_link,
        "assets_with_code_ref": n_ref,
        "assets_unmatched": len(assets["unmatched_assets"]),
        "assets_shop_only": len(assets["shop_assets"]),
        "assets_missing_file": len(assets["missing_file"]),
        "game_images": assets["game_images"],
        "docs": len(specs),
        "spec_docs": len(spec_docs),
        "spec_docs_linked": sum(1 for s in spec_docs if s["state"] == "有連到"),
        "spec_ids": sum(s.get("ids_total", 0) for s in specs),
        "spec_ids_linked": sum(s.get("ids_linked", 0) for s in specs),
        "spec_ids_by_message": sum(1 for s in specs for i in s.get("by_id", []) if any(c["how"] == "編號在提交說明" for c in i["commits"])),
        "spec_ids_by_code_only": sum(1 for s in specs for i in s.get("by_id", []) if all(c["how"] == "編號第一次出現在程式碼" for c in i["commits"])),
    }
    out = {
        "_說明": "B5 資產與規格的連動（console_links.py 產生，不要手改）。how 是怎麼連到的，conf 是把握度（確定／高／中）。找不到的列在 unmatched_assets 與各文件的 unlinked_ids，不猜。",
        "generated": now_ts(), "project": a.project, "repo_head": head, "build_seen": build,
        "stats": stats,
        "assets": assets["linked"],
        "unmatched_assets": assets["unmatched_assets"],
        "shop_assets": assets["shop_assets"],
        "missing_file": assets["missing_file"],
        "unused_assets": assets["unused_assets"],
        "not_in_game_assets": assets["not_in_game_assets"],
        "rules": assets["rules"],
        "specs": specs,
        "commits": commits,
        "seconds": None,
    }
    out["seconds"] = round(time.time() - t0, 1)
    with DataLock(data):
        write_json(os.path.join(data, "links.json"), out)
        write_json(cache_path, cache)
    print("寫好 %s（%.1f 秒）" % (os.path.join(data, "links.json"), out["seconds"]))
    if a.print:
        for k, v in stats.items():
            print("  %-22s %s" % (k, v))


if __name__ == "__main__":
    main()
