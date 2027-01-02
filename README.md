# Console

**Stop babysitting terminals. Let your Claude Code sessions queue their questions, and answer them in one place.**

![A decision card: the AI asks one question with three options; you click one](docs/decision-card.png)

If you run more than one Claude Code session, you know the problem: each one stops and waits for you in its own terminal. You alt-tab between windows, scroll back to find what it asked, and the work stalls on you.

Console is a web page that runs on your own computer and puts everything that is waiting on you into a single inbox.

## What you get

- **One inbox instead of many terminals.** Anything a session needs from you shows up under "For You", with a count. Nothing gets lost in scrollback.
- **Answer in one click.** A question arrives as a short card with two or three options. Pick one and the session carries on. Add a comment if you want, by typing or by voice.
- **Review work without opening files.** Documents and image sets arrive as cards with **Approve** and **Needs changes** buttons. Choosing between several images is one click too.
- **Start a job from the browser.** Pick a folder, a model (Fable, Opus, Sonnet or Haiku, or type another model name; the cheapest is the default) and a permission level such as read-only, then watch what the session says and does. The page shows roughly what each job has cost so far.
- **Several projects, one screen.** Each project has its own tab and its own chat with the session that leads it.
- **It stays on your machine.** The page is served at 127.0.0.1 only. There is no account to create with us and no server of ours in the middle; your Claude Code talks to Anthropic exactly as it already does.
- **English or Traditional Chinese**, switchable in Settings.

![Reviewing a document: read it on the right, approve or ask for changes at the bottom](docs/review-doc.png)

## Who it is for

- You run two or more Claude Code sessions and lose time switching between them.
- You want an AI to do the work while you only make the decisions, without reading terminal output.
- You are not a programmer but want to direct coding agents. The author is not an engineer and uses this every day to run a small game studio with about twenty sessions.

## Why it is built this way

- **One window for the work.** My core starting point was a console that is as friendly as possible to a solo developer. Switching to one window to check images, another to look at code, and somewhere else to look things up is a real nuisance for me. I want to get most of my work done in a single window.
- **Questions become cards.** When something I need to decide is asked in the middle of a chat, it is easy to miss. So it goes into "For You", where I can look at it properly. One decision is one card, not two.
- **What needs me comes first.** The most visible spot belongs to whatever is waiting for my answer or my review. The list shows only what I have not dealt with yet, and when a newer question replaces an old one, the old one should go. Everything else sits somewhere less prominent.
- **Keep only what is useful.** I don't want duplicate features. Similar ones get merged, and anything useless or out of date should not stay. Too much information on the screen is hard for me to read.
- **You choose.** I let Claude Code merge code on its own. But if other people are going to use this, how far the AI may go and which model it runs should be up to them.
- **It should work on my phone too.** When I am at the office I want to carry on from my phone, so the setup I use myself opens on both my computer and my phone. This version opens only on your own computer.

## What it is not (yet)

This is the **minimal version**: decision cards, review cards, chat, and jobs. The fuller console the author uses has more (such as duties that wake a session at set times); those parts are not in this release. The page itself works on a phone: at phone width the layout rearranges and long sections fold away. A few extra tabs are visible but unfinished, and you can ignore them.

Only Claude Code does the work for now. Codex CLI and Gemini CLI are not supported yet; Codex is the next one planned. The setup page marks Codex as "coming soon".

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
| Disk | About 4 MB for this folder, plus Python and Claude Code | SSD |
| Graphics card | Not needed | Not used |
| Browser | A current Chrome or Edge | Chrome |
| Python | 3.10 or newer | 3.11.9 |

How memory adds up: on the developer's machine, each running Claude Code session used about 140 MB on average and up to about 560 MB. Plan for roughly 0.5 GB per session you want open at the same time, on top of what Windows and your browser already use.

The "Minimum" column is our estimate from those measurements. Nobody has run this on a low-end computer yet; if you do, please tell us what happened.

## What is in this version

The minimal version has four parts:

- **Decision cards.** Questions that need your answer show up as short cards.
- **Review cards.** Documents and image sets arrive with **Approve** and **Needs changes** buttons.
- **Chat.** Talk to each project's lead session.
- **Task assignment.** Hand work to Claude Code sessions and watch their progress, using the jobs page.

## Status

**No real person has yet tried installing this on a clean computer.** So far it has only been installed in simulated clean environments on the developer's own machine. Expect rough edges, and please report what breaks.

## Changes since 2026-12-31

- The Assignments tab is grouped by state (not picked up, waiting for you, in progress, on hold, done today), with counts at the top.
- Going back to a project you already opened shows what you last saw right away and then loads only what is new. This is kept in the browser tab's memory, not on disk.
- Decision cards say clearly when they were withdrawn or already answered. Only the first answer counts.
- Chat logs are compressed when sent to the browser.
- Two new server files: `console/play_gate.py` can serve playable builds from a separate address (off unless you set it up), and `console/play_serve.py` makes playable builds load faster.
- Not in this version: ticking off steps in Assignments, the "I'm done" buttons, and dragging tabs into a new order. They need modules this version does not include, so those controls are hidden.

## Changes since 2026-12-11

- The AI window shows each account's 5-hour and 7-day usage bars again, at the top.
- Document cards can carry their full text (`console_show.py --doc ... --body-file`, up to 6,000 characters), so you can read them on a phone without opening anything.
- The home page shows GPUs, usage and the archive list only as your config file says. Sections you have not set up are hidden instead of showing the developer's defaults.
- Each GPU in `gpus.list` can use `source`: the name of a file in your secrets folder. The address and login headers are read from that file at run time and never written into the config file. Requests that carry credentials go over https only and do not follow redirects.
- With no config file, default folders no longer point at the developer's machine. Paths in example configs and code comments are now neutral examples.
- Removed a few internal names and paths from comments and help text.

## License

Apache License 2.0. See LICENSE and NOTICE. Copyright 2026 Solo Game Studio.

## Third-party software

This version bundles no third-party code. It can optionally use Pillow (MIT-CMU), psutil (BSD-3-Clause) and PyJWT (MIT), which you install yourself. The full console also uses mutagen (GPL-2.0+) for the audio tab and pyte (LGPL-3.0) for the terminal bridge; neither is included here, and those features are not part of this version. See THIRD_PARTY.md.

---

# 中控台

**不用再守著一堆終端機。讓每個 Claude Code 把要問你的事排好隊，你在同一個地方回。**

![決定卡：AI 問一個問題、給三個選項，你點一個](docs/decision-card.png)

同時開兩個以上的 Claude Code，就會遇到同一件事：每一個都停在自己的終端機等你。你在視窗之間切來切去、往回捲找它到底問了什麼，進度就卡在你身上。

中控台是一個在你自己電腦上跑的網頁，把所有在等你的事收進同一個收件匣。

## 裝了能得到什麼

- **一個收件匣，取代一堆終端機**：任何一個工作需要你回覆，都會出現在「待我處理」，旁邊有件數，不會淹沒在捲動紀錄裡。
- **點一下就回完**：問題會變成一張短卡，附兩三個選項，選了它就繼續做。想補充可以打字或用語音留言。
- **不用開檔案就能審**：文件和整組圖片會變成卡片，底下有「通過」和「要改」兩顆鈕；幾張圖裡挑一張也是點一下。
- **在瀏覽器裡開工作**：選資料夾、選模型（Fable、Opus、Sonnet、Haiku，也可以自己填型號；預設是最省的那個）、選權限（例如唯讀），然後看它說了什麼、做了什麼。頁面上看得到每件工作目前大約花了多少錢。
- **多個專案同一個畫面**：每個專案一個分頁，各自有跟帶頭那個工作的對話。
- **東西都留在你的電腦**：網頁只開在 127.0.0.1，不用跟我們註冊帳號，中間也沒有我們的伺服器；你的 Claude Code 跟 Anthropic 的連線方式跟原本一樣。
- **中文或英文介面**，在「設定」裡切換。

![審文件：右邊看內容，底下按通過或要改](docs/review-doc.png)

## 適合誰

- 你同時開兩個以上的 Claude Code，時間都花在視窗之間切換。
- 你想讓 AI 做事、自己只做決定，不想讀終端機的輸出。
- 你不是工程師，但想指揮寫程式的 AI。作者自己不是工程師，每天用這套帶二十個左右的工作經營一間小型遊戲工作室。

## 為什麼這樣設計

- **一個視窗做完**：我最核心的出發點，是做一個對單人開發者最友善的中控台，一下要切去看算圖，一下要切去看程式，一下又要去外面找資料，對我來說非常麻煩，我希望大部分的工作在同一個視窗裡就能完成。
- **問題做成卡片**：要我決定的事，直接在對話裡問很容易漏掉，所以要放進「待我處理」讓我仔細看，一個決定就一張卡，不要拆成兩張。
- **先看到要回的**：最顯眼的位置，要留給等我回、等我審的東西，待處理只列我還沒處理的，問題已經被新的取代了，舊的就要撤掉，剩下的放到比較不顯眼的地方。
- **只留有用的**：我不要重複的功能，相近的就合併，沒有用的、過時的不要留著，畫面上訊息太多，我讀起來很吃力。
- **讓你自己選**：我自己會讓 Claude Code 直接合併程式，但這套要給別人用，AI 可以做到哪一步、要用哪個模型，就應該讓用的人自己決定。
- **手機也要能用**：我去公司也想用手機接著用，所以我自己用的那套電腦和手機都能開，這一版只開在你自己的電腦上。

## 這一版還沒有的

這是**最小版**：決定卡、審核卡、對話、派工。作者自己用的完整版還有定時叫醒工作的排程等等，這次沒有放進來。網頁本身可以在手機上用：手機寬度時版面會重排、長的區塊可以收起來。畫面上有幾個分頁還沒整理好，可以先不管。

目前只能用 Claude Code 做事，還不支援 Codex CLI 和 Gemini CLI；Codex 是下一個要接的。設定頁上的 Codex 會標「即將支援」。

## 30 秒安裝

1. 安裝 Python 3.10 以上版本和 Claude Code，並登入 Claude Code。
2. 在這個資料夾打：`python install.py --write-config --backend jobs`
3. 啟動：`python start.py`

瀏覽器會開出中控台。之後要停掉，打 `python start.py --stop`。要看全部選項，打 `python start.py --help`。

想用點兩下的方式？照 `先讀我.txt` 一步一步做（English: `README_FIRST.txt`）。

介面有繁體中文和英文，預設跟著瀏覽器的語言，隨時可以在「設定 → 語言」換。安裝和啟動時視窗裡的訊息也跟著同一個選擇（還沒選之前跟著 Windows 的顯示語言）。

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
| 硬碟 | 這個資料夾約 4 MB，另加 Python 與 Claude Code | 固態硬碟 |
| 顯示卡 | 不需要 | 沒用到 |
| 瀏覽器 | 新版 Chrome 或 Edge | Chrome |
| Python | 3.10 以上 | 3.11.9 |

記憶體怎麼算：在開發者的電腦上，每個執行中的 Claude Code 工作平均用約 140 MB、最多約 560 MB。每多同時開一個工作，請多留大約 0.5 GB，再加上 Windows 和瀏覽器本來就會用的量。

「最低需求」那一欄是我們照上面的量測推估的，還沒有人在低階電腦上跑過；你試了的話請告訴我們結果。

## 這一版有什麼

最小版有四件事：

- **決定卡**：要你回答的問題，用短卡片出現。
- **審核卡**：文件和整組圖片，底下有「通過」和「要改」兩顆鈕。
- **對話**：跟每個專案帶頭的那個工作講話。
- **派工**：把工作交給 Claude Code，在工作頁看進度。

## 現況

**目前沒有真人在乾淨的電腦上試裝過。** 到現在只在開發者自己的電腦上，用模擬的乾淨環境裝過。可能還有不順的地方，壞了請回報。

## 12-31 之後改了什麼

- 「交辦」分頁照狀態分組（沒人接、等你、做中、停著、今天完成），最上面有件數。
- 切回看過的專案，先顯示上次看到的，再只載入新的部分。只放在瀏覽器分頁的記憶體，不寫進硬碟。
- 決定卡會寫清楚「已撤回」或「已經回答了」；同一張卡只算第一次的回答。
- 對話紀錄送到瀏覽器時會壓縮。
- 多兩支伺服器檔：`console/play_gate.py` 讓試玩用另一個網址（沒設定就不作用），`console/play_serve.py` 讓試玩載得快。
- 這一版沒有：在「交辦」裡打勾、「我做完了」這類按鈕、拖曳換分頁順序。這些要靠這一版沒收的模組，所以畫面上不會出現。

## 12-11 之後改了什麼

- AI 視窗最上面放回每個帳號 5 小時和 7 天的用量條。
- 文件卡可以直接帶全文（`console_show.py --doc … --body-file`，最多 6000 字），手機上不用點開就看得到。
- 首頁的顯卡、用量、封存清單完全照設定檔顯示；沒設定的區塊整塊不出現，不會再顯示開發者電腦的預設值。
- 顯卡清單（設定檔 `gpus.list`）每台可以用 `source` 指到 secrets 資料夾裡的一個檔：位址和登入資訊執行時才讀，不寫進設定檔；帶登入資訊的連線只走 https，也不跟著轉址。
- 沒有設定檔時，預設資料夾不再指到開發者電腦的位置；範例設定和程式註解裡的路徑都換成中性的範例。
- 拿掉幾處註解和說明文字裡的內部名稱與路徑。

## 授權

Apache License 2.0，見 LICENSE 與 NOTICE。著作權：Copyright 2026 Solo Game Studio。

## 第三方軟體

這一版沒有附帶任何第三方程式碼。它可以選用 Pillow（MIT-CMU）、psutil（BSD-3-Clause）、PyJWT（MIT），由你自己安裝。完整版的聲音分頁用到 mutagen（GPL-2.0 以上）、終端機橋樑用到 pyte（LGPL-3.0），這兩個都不在這一版裡，相關功能也沒有開。詳見 THIRD_PARTY.md。
