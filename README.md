# Console

A local web page that lets you direct several Claude Code sessions from your browser, using decision cards, chat, and task assignment.

## 30-second install

1. Install Python 3.10 or newer and Claude Code, then sign in to Claude Code.
2. In this folder, run: `python install.py --write-config --backend jobs`
3. Start it: `python start.py`

Your browser opens the console. To stop it later, run `python start.py --stop`. To list every option, run `python start.py --help`.

Prefer double-clicking? See `README_FIRST.txt` for a step-by-step guide (中文版：`先讀我.txt`).

The interface is in English or Traditional Chinese. It follows your browser's language; change it anytime under **Settings → Language**. The console window's install and start messages follow the same choice (or your Windows display language until you pick one).

## Requirements

- Windows only, for now.
- A paid Claude account, signed in to Claude Code on this computer.
- Runs only on this computer, at 127.0.0.1. Nothing is exposed to the internet.

## What computer do I need

No graphics card is needed. The console is a small Python web page; the work is done by Claude Code, which runs on Anthropic's servers, so you need an internet connection.

| | Minimum (estimate, not tested) | Developed and tested on |
|---|---|---|
| System | Windows 10 or 11, 64-bit | Windows 11 Home (build 26300) |
| Processor | Any 4-core CPU from the last several years | AMD Ryzen 9 9950X (16 cores) |
| Memory | 8 GB for 1 to 3 sessions; 16 GB for more | 64 GB |
| Disk | About 3 MB for this folder, plus Python and Claude Code | SSD |
| Graphics card | Not needed | Not used |
| Browser | A current Chrome or Edge | Chrome |
| Python | 3.10 or newer | 3.11.9 |

How memory adds up: on the developer's machine, each running Claude Code session used about 140 MB on average and up to about 560 MB. Plan for roughly 0.5 GB per session you want open at the same time, on top of what Windows and your browser already use.

The "Minimum" column is our estimate from those measurements. Nobody has run this on a low-end computer yet; if you do, please tell us what happened.

## What is in this version

The minimal version has three parts:

- **Decision cards.** Questions that need your answer show up as short cards.
- **Chat.** Talk to each project's lead session.
- **Task assignment.** Hand work to Claude Code sessions and watch their progress, using the jobs page.

## Status

**No real person has yet tried installing this on a clean computer.** So far it has only been installed in simulated clean environments on the developer's own machine. Expect rough edges, and please report what breaks.

## License

Apache License 2.0. See LICENSE and NOTICE. Copyright 2026 Solo Game Studio.

## Third-party software

This version bundles no third-party code. It can optionally use Pillow (MIT-CMU), psutil (BSD-3-Clause) and PyJWT (MIT), which you install yourself. The full console also uses mutagen (GPL-2.0+) for the audio tab and pyte (LGPL-3.0) for the terminal bridge; neither is included here, and those features are not part of this version. See THIRD_PARTY.md.

---

# 中控台

一個在本機執行的網頁，讓你在瀏覽器裡用決定卡、對話和派工，指揮好幾個 Claude Code 工作。

## 30 秒安裝

1. 安裝 Python 3.10 以上版本和 Claude Code，並登入 Claude Code。
2. 在這個資料夾打：`python install.py --write-config --backend jobs`
3. 啟動：`python start.py`

瀏覽器會開出中控台。之後要停掉，打 `python start.py --stop`。要看全部選項，打 `python start.py --help`。

## 需求

- 目前只支援 Windows。
- 需要付費的 Claude 帳號，並在這台電腦登入 Claude Code。
- 只在這台電腦的 127.0.0.1 執行，不對網路公開。

## 需要什麼樣的電腦

不需要顯示卡。中控台本身只是一個很小的 Python 網頁；真正在做事的是 Claude Code，運算在 Anthropic 的伺服器上，所以要有網路。

| | 最低需求（估計，沒有實測） | 開發與測試用的電腦 |
|---|---|---|
| 系統 | Windows 10 或 11，64 位元 | Windows 11 家用版（build 26300） |
| 處理器 | 近幾年的四核心處理器即可 | AMD Ryzen 9 9950X（16 核心） |
| 記憶體 | 同時開 1 到 3 個工作要 8 GB；更多要 16 GB | 64 GB |
| 硬碟 | 這個資料夾約 3 MB，另加 Python 與 Claude Code | 固態硬碟 |
| 顯示卡 | 不需要 | 沒用到 |
| 瀏覽器 | 新版 Chrome 或 Edge | Chrome |
| Python | 3.10 以上 | 3.11.9 |

記憶體怎麼算：在開發者的電腦上，每個執行中的 Claude Code 工作平均用約 140 MB、最多約 560 MB。每多同時開一個工作，請多留大約 0.5 GB，再加上 Windows 和瀏覽器本來就會用的量。

「最低需求」那一欄是我們照上面的量測推估的，還沒有人在低階電腦上跑過；你試了的話請告訴我們結果。

## 這一版有什麼

最小版只有三件事：

- **決定卡**：要你回答的問題，用短卡片出現。
- **對話**：跟每個專案帶頭的那個工作講話。
- **派工**：把工作交給 Claude Code，在工作頁看進度。

## 現況

**目前沒有真人在乾淨的電腦上試裝過。** 到現在只在開發者自己的電腦上，用模擬的乾淨環境裝過。可能還有不順的地方，壞了請回報。

## 授權

Apache License 2.0，見 LICENSE 與 NOTICE。著作權：Copyright 2026 Solo Game Studio。

## 第三方軟體

這一版沒有附帶任何第三方程式碼。它可以選用 Pillow（MIT-CMU）、psutil（BSD-3-Clause）、PyJWT（MIT），由你自己安裝。完整版的聲音分頁用到 mutagen（GPL-2.0 以上）、終端機橋樑用到 pyte（LGPL-3.0），這兩個都不在這一版裡，相關功能也沒有開。詳見 THIRD_PARTY.md。
