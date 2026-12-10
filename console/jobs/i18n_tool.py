r"""雙語字典工具（12-10 OSS，程式格二）。字典在同資料夾 i18n_en.json；用字照 i18n_glossary.md。

  python -X utf8 i18n_tool.py extract <輸出.tsv> <檔案或資料夾>…   把檔案裡的中文字串抽成表（中文<TAB>英文空著<TAB>出處），已在字典的不列
  python -X utf8 i18n_tool.py merge <翻好的.tsv>…                  把「中文<TAB>英文」併進字典（英文空的略過；含 {0} 的進 patterns）
  python -X utf8 i18n_tool.py missing <掃描結果.json> <輸出.tsv>    掃描腳本找到、字典沒有的畫面字串轉成待翻表

翻譯的人只填第二欄，不改第一欄。數字一律寫成 {#}（抽出來時已經換好），英文裡同樣用 {#} 放回數字。
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DICT = os.path.join(HERE, "i18n_en.json")
CJK = re.compile(r"[㐀-鿿豈-﫿]")
LIT = re.compile(r'''"((?:[^"\\\n]|\\.)*)"|'((?:[^'\\\n]|\\.)*)'|`([^`]*)`|>([^<>]+)<|(?:placeholder|title|aria-label)="([^"]*)"''')
NUM = re.compile(r"\d+(?:[.,]\d+)*")
CODE = re.compile(r"[=;{}]|=>|\.(?:join|split|map|length|dataset|textContent)\b|\b(?:const|let|function|return|if)\b|\$\(")


def norm(s):
    return NUM.sub("{#}", s.strip())


def load():
    with open(DICT, encoding="utf-8") as f:
        return json.load(f)


def save(d):
    tmp = DICT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, DICT)


def strip_comments(t, ext):
    if ext == ".py":
        t = re.sub(r'"""[\s\S]*?"""', "", t)
        t = re.sub(r"(?m)#.*$", "", t)
    elif ext in (".js", ".html", ".css"):
        t = re.sub(r"/\*[\s\S]*?\*/", "", t)
        t = re.sub(r"(?m)^\s*//.*$", "", t)
        t = re.sub(r"<!--[\s\S]*?-->", "", t)
    return t


def pieces(s):
    """一個字面字串裡 ${…} 與 %s 之間的中文段落各自成一條（拼接出來的整句由掃描腳本補）。"""
    for part in re.split(r"\$\{[^}]*\}|%[sd]|%\([a-z_]+\)[sd]|\{[a-z_0-9]*\}", s):
        part = part.replace("\\n", "\n")
        for line in part.split("\n"):
            if CJK.search(line):
                yield norm(line)


def files_of(args):
    for a in args:
        if os.path.isdir(a):
            for r, ds, fs in os.walk(a):
                ds[:] = [x for x in ds if x not in (".git", "__pycache__", "mods", "bridge")]
                for f in fs:
                    if f.endswith((".py", ".js", ".html")) and "_test" not in f and not f.endswith("_e2e.py"):
                        yield os.path.join(r, f)
        else:
            yield a


def extract(out, args):
    d = load()
    have = set(d.get("exact", {})) | set(d.get("patterns", {}))
    rows, seen = [], set()
    for p in files_of(args):
        ext = os.path.splitext(p)[1]
        with open(p, encoding="utf-8", errors="ignore") as f:
            t = strip_comments(f.read(), ext)
        for m in LIT.finditer(t):
            s = next((g for g in m.groups() if g), "")
            for k in pieces(s):
                if CODE.search(k.replace("{#}", "")):   # 抓到的是程式碼（例如 template 字串裡的 JS），不是畫面上的字
                    continue
                if k and k not in have and k not in seen and not re.fullmatch(r"[\W\d{}#]*", k):
                    seen.add(k)
                    rows.append((k, "", os.path.basename(p)))
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write("中文\t英文\t出處\n")
        for r in rows:
            f.write("\t".join(x.replace("\t", " ") for x in r) + "\n")
    print("抽出 %d 條還沒進字典的中文 → %s" % (len(rows), out))


def merge(paths):
    d = load()
    ex, pa = d.setdefault("exact", {}), d.setdefault("patterns", {})
    n = 0
    for p in paths:
        with open(p, encoding="utf-8-sig") as f:
            for i, ln in enumerate(f):
                c = ln.rstrip("\n").split("\t")
                if i == 0 and c[0] == "中文" or len(c) < 2 or not c[1].strip():
                    continue
                zh, en = c[0].strip(), c[1].strip()
                if CJK.search(en):
                    print("略過（英文欄還有中文）：%s" % zh)
                    continue
                (pa if re.search(r"\{\d+\}", zh) else ex)[zh if re.search(r"\{\d+\}", zh) else norm(zh)] = en
                n += 1
    save(d)
    print("併入 %d 條；字典現在 exact %d、patterns %d" % (n, len(ex), len(pa)))


def missing(scan, out):
    with open(scan, encoding="utf-8") as f:
        s = json.load(f)
    d = load()
    have = set(d.get("exact", {})) | set(d.get("patterns", {}))
    rows = [(k, "", "畫面：" + ",".join(v)) for k, v in sorted(s.get("miss", {}).items()) if k not in have]
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write("中文\t英文\t出處\n")
        for r in rows:
            f.write("\t".join(r) + "\n")
    print("畫面上還沒翻的 %d 條 → %s" % (len(rows), out))


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) >= 3 and a[0] == "extract":
        extract(a[1], a[2:])
    elif len(a) >= 2 and a[0] == "merge":
        merge(a[1:])
    elif len(a) == 3 and a[0] == "missing":
        missing(a[1], a[2])
    else:
        sys.exit(__doc__)
