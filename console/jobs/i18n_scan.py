r"""英文模式畫面掃描（12-10 OSS 雙語，程式格二）：新裝一份最小包（工作頁模式、假的 claude），用英文開首頁每個分頁、設定、AI 視窗、
精靈，在 AI 視窗開一件工作跑到完成；列出畫面上還看得到的中文（使用者自己打的字不算），結果寫成 JSON，順便各截一張圖。

  python -X utf8 i18n_scan.py <暫存資料夾> [--pack <最小包或程式庫資料夾>] [--fake <fake_claude.py>] [--zh]

  --pack 預設本檔所在的包（console\jobs 往上兩層）；--fake 預設同資料夾的 fake_claude.py；--zh 改用中文模式截圖（給像素比對用，不算中文）
  --cards 送四種卡各一張，走一遍「有卡片時」的畫面（卡片內容用英文，當成 AI 寫的內容）
  --real 用這台真的 claude（帳號＝目前 CLAUDE_CONFIG_DIR）跑那一件工作，截給人看的圖用；Haiku 一句，約 US$0.001
結果：<暫存資料夾>\scan.json（{"count": 還看得到的中文條數, "miss": {字串: [哪一頁]}}），截圖 <暫存資料夾>\shots\*.png。
結束碼：0＝英文模式畫面上沒有中文；1＝還有（清單見 scan.json；轉待翻表：python i18n_tool.py missing scan.json todo.tsv）。
"""
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tarfile
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
a = sys.argv[1:]
if not a or a[0].startswith("--"):
    sys.exit(__doc__)
BASE = os.path.abspath(a[0])
opt = lambda k, d: a[a.index(k) + 1] if k in a else d  # noqa: E731
REPO = opt("--pack", os.path.dirname(os.path.dirname(HERE)))
FAKE = opt("--fake", os.path.join(HERE, "fake_claude.py"))
LANG = "zh" if "--zh" in a else "en"
REAL = "--real" in a
CARDS = "--cards" in a   # 新裝後用包裡的 console_show.py 送決定題、圖片組、選圖、文件各一張，走待我處理：清單、點開、作答、送出、紀錄
PACK, HOME, BIN, SHOTS = (os.path.join(BASE, x) for x in ("pack", "home", "bin", "shots"))
WORK = os.path.join(BASE, "my_project")
os.makedirs(WORK, exist_ok=True)
for fn, body in (("notes.txt", "Ideas for the next level.\n"), ("todo.md", "- fix the jump\n")):   # 讓工作有東西可讀
    with open(os.path.join(WORK, fn), "w", encoding="utf-8") as f:
        f.write(body)
for d in (PACK, HOME, BIN, SHOTS, WORK, os.path.join(HOME, "tmp"), os.path.join(HOME, "AppData", "Roaming"), os.path.join(HOME, "AppData", "Local")):
    os.makedirs(d, exist_ok=True)
if os.path.isdir(os.path.join(REPO, ".git")):
    tarfile.open(fileobj=io.BytesIO(subprocess.run(["git", "-C", REPO, "archive", "HEAD"], capture_output=True, check=True).stdout)).extractall(PACK)
else:
    shutil.copytree(REPO, PACK, dirs_exist_ok=True)
if REAL:
    BIN = os.path.dirname(shutil.which("claude"))
else:
    shutil.copy2(FAKE, os.path.join(BIN, "fake_claude.py"))
    with open(os.path.join(BIN, "claude.cmd"), "w", encoding="ascii") as f:
        f.write('@"%s" "%s" %%*\r\n' % (sys.executable, os.path.join(BIN, "fake_claude.py")))
ACCOUNT_DIR = os.environ.get("CLAUDE_CONFIG_DIR") or ""
sr = os.environ.get("SystemRoot", r"C:\Windows")
env = {k: v for k, v in os.environ.items() if not (k.startswith(("HERDR_", "CLAUDE", "ANTHROPIC_", "BRIDGE_")) or k in ("PATH", "PYTHONPATH"))}
env.update(USERPROFILE=HOME, HOME=HOME, TEMP=os.path.join(HOME, "tmp"), TMP=os.path.join(HOME, "tmp"), PYTHONUTF8="1",
           APPDATA=os.path.join(HOME, "AppData", "Roaming"), LOCALAPPDATA=os.path.join(HOME, "AppData", "Local"),
           PATH=os.pathsep.join([BIN, os.path.dirname(sys.executable), os.path.join(sr, "System32"), sr]))
s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
sp = subprocess.Popen([sys.executable, "start.py", "--no-browser", "--port", str(port)], cwd=PACK, env=env, stdin=subprocess.DEVNULL,
                      stdout=open(os.path.join(BASE, "start_out.txt"), "w", encoding="utf-8"), stderr=subprocess.STDOUT)
base = "http://127.0.0.1:%d" % port
CJK = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")
NUM = re.compile(r"\d+(?:[.,]\d+)*")
miss = {}

# 畫面上看得到的中文：可見的文字節點與 placeholder/title/aria-label（輸入框、textarea、contenteditable、data-i18n-skip 裡的不算）
JS_SCAN = r"""() => {
  const CJK=/[\u3400-\u9fff\uf900-\ufaff]/, out=[];
  const skip=e=>{for(;e&&e.nodeType===1;e=e.parentElement){const t=e.tagName;if(t==='TEXTAREA'||t==='SCRIPT'||t==='STYLE'||t==='INPUT'||e.isContentEditable||e.hasAttribute('data-i18n-skip'))return true}return false};
  const vis=e=>{if(!e)return false;const r=e.getClientRects();if(!r.length)return false;const s=getComputedStyle(e);return s.visibility!=='hidden'&&s.display!=='none'&&+s.opacity!==0};
  const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let n;
  while((n=w.nextNode())){const v=n.nodeValue.trim();if(v&&CJK.test(v)&&!skip(n.parentElement)&&vis(n.parentElement))out.push(v)}
  document.querySelectorAll('[placeholder],[title],[aria-label]').forEach(e=>{if(skip(e.parentElement)||!vis(e))return;for(const a of ['placeholder','title','aria-label']){const v=e.getAttribute(a);if(v&&CJK.test(v))out.push(v)}});
  document.querySelectorAll('select').forEach(e=>{if(skip(e.parentElement)||!vis(e))return;for(const o of e.options)if(CJK.test(o.text))out.push(o.text.trim())});
  document.querySelectorAll('input[value]').forEach(e=>{if(!vis(e)||e.value!==e.getAttribute('value'))return;if(CJK.test(e.value))out.push(e.value)});   // 頁面預先填的值
  if(CJK.test(document.title))out.push(document.title);
  return out}"""


def scan(pg, where, shot=True):
    print("  掃 " + where, flush=True)
    if shot:
        pg.screenshot(path=os.path.join(SHOTS, where + ".png"))
    if LANG != "en":
        return
    for fr in pg.frames:
        try:
            got = fr.evaluate(JS_SCAN)
        except Exception:  # noqa: BLE001
            continue
        for v in got:
            if v.startswith("REPORT "):   # 假 claude 回的內容（真的時候是 AI 的回答，跟使用者的語言走，不算畫面字）
                continue
            k = NUM.sub("{#}", v)
            miss.setdefault(k, [])
            if where not in miss[k]:
                miss[k].append(where)


def step(name, fn):
    try:
        fn()
    except Exception as e:  # noqa: BLE001
        print("  %s 沒做成：%s" % (name, str(e).splitlines()[0][:160]))


def send_cards():
    """用包裡的 console_show.py 送四種卡到首頁那個專案（總監）。"""
    from PIL import Image, ImageDraw
    pj = json.load(open(os.path.join(PACK, "資料", "網站", "控制台", "projects.json"), encoding="utf-8-sig"))
    proj = next((p["path"] for p in pj if p.get("home")), pj[0]["path"])
    imgs = []
    for i, c in enumerate(((200, 80, 80), (80, 160, 90), (70, 110, 200))):
        f = os.path.join(BASE, "art_%d.png" % (i + 1))
        im = Image.new("RGB", (480, 320), c); ImageDraw.Draw(im).text((20, 20), "Option %d" % (i + 1), fill=(255, 255, 255)); im.save(f)
        imgs.append(f)
    pdir = os.path.join(PACK, "資料", "網站", *proj.split("/"))
    with open(os.path.join(pdir, "level_draft.html"), "w", encoding="utf-8") as f:
        f.write("<!DOCTYPE html><html><body><h1>Level 1 draft</h1><p>Three rooms, one boss.</p></body></html>")
    cs = [sys.executable, os.path.join(PACK, "console", "console_show.py"), proj]
    for extra in (["--ask", "Which art style should the title screen use?", "--options", "Pixel", "Painted", "Flat", "--context", "Title screen look"],
                  ["--images"] + imgs[:2] + ["--title", "Enemy sprites, batch 1"],
                  ["--pick"] + imgs + ["--title", "Pick a logo direction"],
                  ["--doc", "level_draft.html", "--title", "Level 1 design draft"]):
        r = subprocess.run(cs + extra, cwd=os.path.join(PACK, "console"), env=env, capture_output=True, timeout=60)
        print("  送卡 %s：%s" % (extra[0], (r.stdout + r.stderr).decode("utf-8", "replace").strip()[-120:]), flush=True)


def cards(pg):
    send_cards()
    pg.reload(wait_until="load"); pg.wait_for_timeout(5000)
    step("待我處理", lambda: (pg.evaluate("()=>setTab('todo')"), pg.wait_for_timeout(1500)))
    scan(pg, "cards_list")
    acts = r"""() => {   // 點開的卡：決定題選第一個選項、圖片組每張按 OK、選圖選第一張、文件按 Approve，再按 Send
      const d=document.getElementById('tDetail'); if(!d) return 'no detail';
      const vis=b=>b.getClientRects().length&&!b.disabled, bs=()=>[...d.querySelectorAll('button')].filter(vis), T=b=>b.textContent.trim();
      const done=[];
      for(const b of bs()) if(/^OK$/.test(T(b))){b.click();done.push('OK')}
      const pick=bs().find(b=>/^(Pixel|Pick this)$/.test(T(b))); if(pick){pick.click();done.push(T(pick))}
      const ap=bs().find(b=>/^Approve$/.test(T(b))); if(ap){ap.click();done.push('Approve');return done.join(',')}
      const sd=bs().find(b=>/^Send$/.test(T(b))); if(sd){sd.click();done.push('Send')}
      return done.join(',')}"""
    for i in range(4):
        n = pg.evaluate("()=>{const l=document.getElementById('tList');return l?[...l.children].filter(x=>x.getClientRects().length).length:0}")
        if not n:
            break
        step("點開第 %d 張" % (i + 1), lambda: (pg.evaluate("()=>[...document.getElementById('tList').children].filter(x=>x.getClientRects().length)[0].click()"), pg.wait_for_timeout(2500)))
        scan(pg, "card_%d_open" % (i + 1))
        print("  作答：", pg.evaluate(acts), flush=True)
        pg.wait_for_timeout(1500)
        step("直接送出", lambda: pg.evaluate("()=>{const b=[...document.querySelectorAll('button')].find(b=>b.textContent.trim()==='Send anyway'&&b.getClientRects().length);if(b)b.click()}"))
        pg.wait_for_timeout(2500)
        scan(pg, "card_%d_sent" % (i + 1))
    step("紀錄", lambda: (pg.evaluate("()=>setTab('log')"), pg.wait_for_timeout(2000)))
    scan(pg, "cards_log")
    step("紀錄第一項", lambda: (pg.evaluate("()=>{const l=document.getElementById('dList');const x=l&&[...l.querySelectorAll('[data-id],.item,button,li')].find(e=>e.getClientRects().length);if(x)x.click()}"), pg.wait_for_timeout(2000)))
    scan(pg, "cards_log_open")


try:
    for _ in range(240):   # 安裝加啟動，慢的電腦要一兩分鐘；伺服器回任何 HTTP 狀態就算起來了
        time.sleep(1)
        try:
            urllib.request.urlopen(base + "/__setup/wizard", timeout=3)
            break
        except urllib.error.HTTPError:
            break
        except Exception:  # noqa: BLE001
            pass
    if REAL and ACCOUNT_DIR:   # 跟一般使用者一樣在設定檔指定帳號資料夾（只寫資料夾位置，不碰裡面的檔）
        cp = os.path.join(PACK, "console", "console_config.json")
        with open(cp, encoding="utf-8-sig") as f:
            cfg = json.load(f)
        cfg.setdefault("ai", {})["accounts"] = [{"name": "My account", "config_dir": ACCOUNT_DIR}]
        with open(cp, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=1)
    from playwright.sync_api import sync_playwright
    pw = sync_playwright().start()
    b = pw.chromium.launch()
    ctx = b.new_context(viewport={"width": 1440, "height": 900}, locale="en-US" if LANG == "en" else "zh-TW")
    ctx.add_init_script("try{localStorage.setItem('console_lang','%s')}catch(e){}" % LANG)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:160]))

    # 1 精靈：第一步、加專案資料夾
    pg.goto(base + "/__setup/wizard", wait_until="load"); pg.wait_for_timeout(3000)
    scan(pg, "wizard_1")
    step("精靈怎麼接", lambda: (pg.evaluate("()=>[...document.querySelectorAll('button')].filter(b=>/怎麼接|How to connect/.test(b.textContent)).forEach(b=>b.click())"), pg.wait_for_timeout(800)))
    scan(pg, "wizard_howto")
    step("精靈下一步", lambda: (pg.locator("#next1").click(), pg.wait_for_timeout(1500)))
    step("精靈加資料夾", lambda: (pg.locator("#fpath").fill(WORK), pg.locator("#fadd").click(), pg.wait_for_timeout(2500)))
    scan(pg, "wizard_2")
    for i in (3, 4):   # 第 3、4 步（完整版的，工作頁模式也看得到頁籤）
        step("精靈第 %d 步" % i, lambda i=i: (pg.evaluate("i=>document.querySelectorAll('#steps button')[i-1].click()", i), pg.wait_for_timeout(1200)))
        scan(pg, "wizard_%d" % i)
    pg.goto(base + "/__setup/page", wait_until="load"); pg.wait_for_timeout(3000)
    scan(pg, "setup_page")

    # 2 首頁每個分頁
    pg.goto(base + "/" + urllib.parse.quote("控制台") + "/", wait_until="load"); pg.wait_for_timeout(6000)
    scan(pg, "home")
    step("首頁每一列點開", lambda: (pg.evaluate("()=>document.querySelectorAll('details.v49row').forEach(d=>d.open=true)"), pg.wait_for_timeout(2500)))
    scan(pg, "home_open")
    pg.reload(wait_until="load"); pg.wait_for_timeout(5000)
    tabs = pg.evaluate("() => [...document.querySelectorAll('.tab[data-tab]')].filter(t=>!t.hidden&&t.getClientRects().length).map(t=>t.dataset.tab)")
    for t in tabs:
        if t == "aiwin":
            continue
        step("分頁 " + t, lambda t=t: (pg.evaluate("t=>setTab(t)", t), pg.wait_for_timeout(1500)))
        scan(pg, "tab_" + t)
    step("設定", lambda: (pg.evaluate("()=>document.getElementById('cfg').click()"), pg.wait_for_timeout(1200)))
    scan(pg, "settings")
    step("關設定", lambda: pg.keyboard.press("Escape"))
    step("快捷鍵", lambda: (pg.evaluate("()=>openHelp()"), pg.wait_for_timeout(800)))
    scan(pg, "shortcuts")
    step("關快捷鍵", lambda: pg.keyboard.press("Escape"))

    # 3 AI 視窗：開一件工作跑到完成
    if CARDS:
        cards(pg)
    step("AI 視窗", lambda: (pg.evaluate("()=>setTab('aiwin')"), pg.wait_for_timeout(3000)))
    scan(pg, "aiwin")
    fr = next((f for f in pg.frames if "/__jobs/" in f.url), None)

    def job():
        fr.select_option("#model", index=0)
        fr.click("#open"); pg.wait_for_timeout(2500)
        fr.fill("#text", "What files are in this folder? Answer in one short sentence." if REAL else "hello"); fr.click("#send")
        for _ in range(90 if REAL else 40):
            pg.wait_for_timeout(1000)
            t = fr.inner_text("#log")
            if "這一輪結束" in t or "Turn finished" in t:
                break
        pg.wait_for_timeout(1500)
    if fr:
        step("開工作", job)
    scan(pg, "job_done")
    b.close(); pw.stop()
finally:
    subprocess.run([sys.executable, "start.py", "--stop"], cwd=PACK, env=env, capture_output=True, timeout=120)

res = {"lang": LANG, "count": len(miss), "miss": miss, "page_errors": errs[:20], "shots": SHOTS}
with open(os.path.join(BASE, "scan.json"), "w", encoding="utf-8") as f:
    json.dump(res, f, ensure_ascii=False, indent=1)
print("模式 %s：畫面上還有中文 %d 條；頁面錯誤 %d 個；結果 %s" % (LANG, len(miss), len(errs), os.path.join(BASE, "scan.json")))
sys.exit(1 if miss else 0)
