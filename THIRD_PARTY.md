# Third-party software / 第三方軟體

This package bundles no third-party code. Its programs import three Python packages from outside the standard library, and all three are optional: if one is not installed, the feature that uses it turns off and everything else keeps working.

Versions and licenses were read on 2026-12-10 from the installed package metadata (`importlib.metadata`), not estimated.

這個包沒有附任何第三方程式碼。包裡的程式只 import 三個標準庫以外的 Python 套件，三個都是選用：沒裝時，用到它的功能就關掉，其他照常。

版本與授權在 2026-12-10 讀自已安裝套件的資料（`importlib.metadata`），沒有估。

| Package / 套件 | Version / 版本 | License / 授權 | Used by / 誰用 | Without it / 沒裝時 |
|---|---|---|---|---|
| Pillow | 11.3.0 | MIT-CMU | console_lib.py, console_links.py | Image sizes come from the file header; no thumbnails / 圖片尺寸改讀檔頭，沒有縮圖 |
| psutil | 7.2.2 | BSD-3-Clause | console_deliver.py, console_watch.py, start.py | Falls back to a plain "is this process alive" check, so a reused process id can be mistaken for the old one / 改用只看「程序在不在」的簡單判斷，程序編號被重用時可能認錯 |
| PyJWT | 2.13.0 | MIT | cf_access.py | No Cloudflare Access sign-in check (remote access only; not needed on 127.0.0.1) / 不驗 Cloudflare Access 登入（只有遠端連線用，127.0.0.1 不需要） |

## Full version only / 完整版另有

The full console adds a terminal bridge (pywinpty, pyte, wcwidth, xterm.js) and extra tabs (for example audio, which uses mutagen, GPL-2.0-or-later). None of these is in this package.

完整版另外有終端橋樑（pywinpty、pyte、wcwidth、xterm.js）和更多分頁（例如聲音分頁，用 mutagen，GPL-2.0-or-later）。這些都不在這個包裡。
