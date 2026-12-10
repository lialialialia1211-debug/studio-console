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
