"""外部工具的狀態（開工清單 B6）：GitHub 開著的 PR、Linear 還沒完成的工單。只讀，不寫回去。
設定在 home_config.json 各專案的 "external"：{"github": "owner/repo", "linear_team": "<team id>"}。
金鑰照規矩只從 secrets 讀，值不印出、不寫進任何輸出。結果快取 5 分鐘（external_cache.json）。
"""
import json
import os
import subprocess
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "external_cache.json")
import console_config as _cfg  # noqa: E402  12-04 C3：沒有設定檔時照舊
LINEAR_KEY = _cfg.secret_file(_cfg.get("integrations.linear.key_file", "linear.key"), os.path.join(os.path.dirname(HERE), "secrets", "linear.key"))
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
TTL = 300
DESC_MAX = 2500   # 點開看的內容最多帶這麼多字，太長的到原站看


class Why(Exception):
    """讀不到的白話原因（給頁面看；不含金鑰、不含完整錯誤輸出）。"""


def _clip(s, n=120):
    """外部錯誤訊息只留第一行、限長，看起來像金鑰的字串遮掉。"""
    import re
    line = next((x.strip() for x in str(s or "").splitlines() if x.strip()), "")
    return re.sub(r"(gh[pousr]_|lin_api_|github_pat_)[A-Za-z0-9_]+|[A-Za-z0-9_\-]{32,}", "（遮掉）", line)[:n]


def github_prs(repo):
    try:
        return _github_prs(repo)
    except Why:
        raise
    except FileNotFoundError:
        raise Why("這台沒有 gh（GitHub 命令列工具），或不在 PATH 裡")
    except subprocess.TimeoutExpired:
        raise Why("GitHub 40 秒沒回應（網路慢或斷線）")
    except ValueError:
        raise Why("gh 回的資料看不懂")


def _github_prs(repo):
    r = subprocess.run(["gh", "pr", "list", "--repo", repo, "--state", "open", "--limit", "30",
                        "--json", "number,title,author,isDraft,reviewDecision,updatedAt,createdAt,url,body,assignees,reviewRequests"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=40, creationflags=NOWIN)
    if r.returncode != 0:
        err = (r.stderr or "") + (r.stdout or "")
        low = err.lower()
        if "auth login" in low or "not logged" in low or "authentication" in low or "http 401" in low:
            raise Why("gh 還沒登入或登入過期（要本人在這台跑 gh auth login）")
        if "could not resolve to a repository" in low or "http 404" in low or "not found" in low:
            raise Why("找不到程式庫 %s（名字寫錯，或這個帳號沒權限）" % repo)
        if "could not resolve host" in low or "connect" in low or "timeout" in low or "network" in low:
            raise Why("連不上 GitHub（網路）")
        if "rate limit" in low:
            raise Why("GitHub 暫時限制查詢次數，等一下會自己恢復")
        raise Why("gh 回報錯誤（結束碼 %d）：%s" % (r.returncode, _clip(err) or "沒有訊息"))
    out = []
    for p in json.loads(r.stdout or "[]"):
        review = {"APPROVED": "已核准", "CHANGES_REQUESTED": "要求修改", "REVIEW_REQUIRED": "等審查"}.get(p.get("reviewDecision") or "", "")
        out.append({"n": p["number"], "title": p["title"][:80], "by": (p.get("author") or {}).get("login", ""),
                    "state": "草稿" if p.get("isDraft") else (review or "開著"), "updated": p.get("updatedAt", ""), "url": p.get("url", ""),
                    # 本人 12-04：列出時間、上傳者、有沒有指定人；點開看內容
                    "created": p.get("createdAt", ""),
                    "to": [a.get("login", "") for a in (p.get("assignees") or []) if a.get("login")],
                    "reviewers": [x.get("login") or x.get("name") or x.get("slug") or "" for x in (p.get("reviewRequests") or [])],
                    "desc": (p.get("body") or "").strip()[:DESC_MAX]})
    return out


def linear_issues(team):
    import urllib.error
    try:
        return _linear_issues(team)
    except Why:
        raise
    except FileNotFoundError:
        raise Why("Linear 金鑰檔不在（secrets 資料夾的 %s）" % os.path.basename(LINEAR_KEY))
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise Why("Linear 不接受這把金鑰（HTTP %d：金鑰失效或沒權限）" % e.code)
        raise Why("Linear 回 HTTP %d" % e.code)
    except urllib.error.URLError:
        raise Why("連不上 Linear（網路）")
    except TimeoutError:
        raise Why("Linear 30 秒沒回應（網路慢或斷線）")
    except OSError as e:
        raise Why("讀不到 Linear 金鑰檔或連不上（%s）" % type(e).__name__)
    except ValueError:
        raise Why("Linear 回的資料看不懂")


def _linear_issues(team):
    q = ('{ team(id: "%s") { issues(first: 50, orderBy: updatedAt, filter: {state: {type: {in: ["started", "unstarted"]}}}) '
         '{ nodes { identifier title url updatedAt createdAt description priorityLabel state { name type } assignee { displayName } '
         'creator { displayName } labels { nodes { name } } } } } }' % team)
    with open(LINEAR_KEY, encoding="utf-8") as f:
        key = f.read().strip()
    req = urllib.request.Request("https://api.linear.app/graphql", data=json.dumps({"query": q}).encode("utf-8"),
                                 headers={"Authorization": key, "Content-Type": "application/json", "User-Agent": "console-status"})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.loads(r.read().decode("utf-8"))
    if d.get("errors"):
        e0 = (d["errors"][0] or {}) if isinstance(d["errors"], list) and d["errors"] else {}
        raise Why("Linear 回報查詢錯誤：%s" % (_clip(e0.get("message") if isinstance(e0, dict) else "") or "沒有訊息"))
    if not (d.get("data") or {}).get("team"):
        raise Why("找不到這個 Linear 團隊（team id 寫錯，或金鑰沒權限）")
    nodes = (((d.get("data") or {}).get("team") or {}).get("issues") or {}).get("nodes") or []
    return [{"id": n["identifier"], "title": n["title"][:80], "state": (n.get("state") or {}).get("name", ""),
             "started": (n.get("state") or {}).get("type") == "started", "who": (n.get("assignee") or {}).get("displayName", ""),
             "updated": n.get("updatedAt", ""), "url": n.get("url", ""),
             "created": n.get("createdAt", ""), "by": (n.get("creator") or {}).get("displayName", ""),
             "priority": n.get("priorityLabel") or "", "labels": [x.get("name", "") for x in ((n.get("labels") or {}).get("nodes") or [])],
             "desc": (n.get("description") or "").strip()[:DESC_MAX]} for n in nodes]


def conf_problems(p):
    """home_config.json 一筆有 external 的專案缺什麼、寫錯什麼（白話，一條一句）；都對回空清單。"""
    out = []
    for k, what in (("key", "首頁用的代號"), ("console", "中控台的專案名")):
        if not isinstance(p.get(k), str) or not p.get(k).strip():
            out.append("home_config.json 這個專案少了 %s（%s）" % (k, what))
    ext = p.get("external")
    if not isinstance(ext, dict):
        return out + ['external 要寫成 {"github": "擁有者/程式庫", "linear_team": "團隊代號"}，現在不是']
    for k in ("github", "linear_team"):
        if ext.get(k) is not None and not (isinstance(ext.get(k), str) and ext.get(k).strip()):
            out.append("external 的 %s 要是一段文字" % k)
    if not ext.get("github") and not ext.get("linear_team"):
        out.append("external 裡 github 和 linear_team 都沒寫，不知道要讀哪裡")
    return out


def status(projects, force=False):
    """projects: home_config entries. Returns {"items": [{key, prs, issues, errors}]}; uses the cache while it is fresh (force=True 不管快取當場重讀)."""
    try:
        c = json.load(open(CACHE, encoding="utf-8"))
    except (OSError, ValueError):
        c = {}
    if not force and time.time() - c.get("ts", 0) < TTL and c.get("data"):
        return c["data"]
    items = []
    for p in projects:
        ext = p.get("external") if isinstance(p, dict) else None
        if not ext:
            continue
        it = {"key": p.get("key") or p.get("console") or "", "console": p.get("console"), "errors": []}
        bad = conf_problems(p)   # 寫錯的那一筆只在自己那一塊寫原因，其他專案照常讀
        if bad:
            it["errors"] += bad
            items.append(it)
            continue
        if ext.get("github") and _cfg.enabled("github"):  # 設定檔關掉就當沒設（12-04 C3）
            try:
                it["prs"] = github_prs(ext["github"])
            except Exception as e:  # noqa: BLE001
                it["errors"].append("GitHub 讀不到：%s" % (e if isinstance(e, Why) else type(e).__name__))
        if ext.get("linear_team") and _cfg.enabled("linear"):
            try:
                it["issues"] = linear_issues(ext["linear_team"])
            except Exception as e:  # noqa: BLE001
                it["errors"].append("Linear 讀不到：%s" % (e if isinstance(e, Why) else type(e).__name__))
        items.append(it)
    data = {"items": items, "fetched": int(time.time())}
    tmp = "%s.%d.tmp" % (CACHE, os.getpid())   # 首頁狀態與程式頁可能同時重讀：先寫暫存再換名，不會讀到寫一半的檔
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"ts": time.time(), "data": data}, f, ensure_ascii=False)
    os.replace(tmp, CACHE)
    return data


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = json.load(open(os.path.join(HERE, "home_config.json"), encoding="utf-8"))
    d = status(cfg.get("projects", []))
    for it in d["items"]:
        print(it["key"], "PR", len(it.get("prs", [])), "工單", len(it.get("issues", [])), it["errors"])
        for x in it.get("prs", [])[:5]:
            print("   PR #%s %s｜%s｜%s" % (x["n"], x["title"][:40], x["state"], x["by"]))
        for x in it.get("issues", [])[:5]:
            print("   %s %s｜%s｜%s" % (x["id"], x["title"][:40], x["state"], x["who"]))
