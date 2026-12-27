Console (minimal edition): install it on your own Windows PC

What this is
  A web page that runs only on your own computer. In your browser you start "jobs" and hand them to Claude Code;
  you can see what it did and what it said.
  The minimal edition covers decision cards, chat and assigning jobs. Other tabs are not polished yet in this edition; you can ignore them.
  The interface follows your browser's language (English unless your browser is set to Chinese). To switch, open Settings and pick Language.

1. Prepare (once, about 10 minutes)
  1. Windows 10 or 11.
  2. Python 3.10 or later: download the Windows installer from python.org.
     On the installer's first screen, tick "Add python.exe to PATH", then click Install Now.
  3. Claude Code: install it following Anthropic's official instructions. Then open "Terminal" (search the Start menu for
     "Terminal" or "PowerShell"), type claude and press Enter, sign in once with your own account, and type /exit when you
     see the prompt. A paid Claude account is required.
  4. Chrome or Edge.

2. Download and unzip
  1. Download studio-console-main.zip (on the GitHub project page: "Code" -> "Download ZIP").
  2. Right-click the zip -> "Extract All", and choose a place under Documents, e.g. Documents\Console.
  You're on track when: there is a studio-console-main folder inside, and opening it shows "啟動中控台.cmd" (start),
  "停止中控台.cmd" (stop), README_FIRST.txt and a console folder.
  "This folder" below always means studio-console-main.

3. Start
  Double-click "啟動中控台.cmd" (Start Console).
  The first time, it installs itself (it only writes inside this folder: no system changes, no administrator rights,
  nothing else to download). This takes a few seconds to a minute.
  You're on track when: a black window opens with a line ending in "http://127.0.0.1:8001/__setup/wizard",
  and your browser opens the first-time setup page. Keep the black window open; closing it stops the Console.
  If the black window says something needs fixing first, fix that and double-click again (finished steps are not redone).
  If it says port 8001 is already in use, the Console is probably already running: just look at your browser.
  The black window follows the same language: your choice under Settings -> Language, or before you have
  chosen, your Windows display language. Folder names it creates (資料\工作室, 資料\網站) and the
  address path /控制台/ stay in Chinese; they are just names and work the same.

4. First-time setup (the page in your browser)
  1. "Check services" at the top: Claude Code should show Connected. GitHub, Codex, Linear and the rest are optional; skip them.
  2. "Project folders": paste the full path of a folder you want Claude to work in (e.g. D:\AI\try-it) and click "Add".
     A new, empty folder is best for a first try. Claude can only work inside folders you add here.
  3. "Permissions" and "Open sessions" are for the full edition; you don't need them.

5. Your first job
  1. Open the Console: http://127.0.0.1:8001/
  2. Top right, click "System" -> "AI Window". "Start a job" is on the left.
  3. Fill in a name (anything), Project folder (pick the one you added in setup), Model: keep the default (Haiku, the cheapest),
     Permission "Can edit files in this folder", then click "Start job".
  4. Type a message in the box at the bottom right, e.g. "Create hello.txt in this folder containing one line: hello."
     and click "Send" (or press Ctrl+Enter).
  You're on track when: within a few seconds the right side shows "Wrote file: hello.txt" and Claude's reply, ending with
  "Turn finished (done ...)". Open the folder and you'll see hello.txt.

6. Stopping and next time
  Stop: double-click "停止中控台.cmd" (Stop Console), or close the black window.
        The stop window ends with "Press any key to continue . . ."; that means it is done. Press any key to close it.
  Next time: double-click "啟動中控台.cmd" again; it starts in seconds without reinstalling.

7. Uninstall (or start over)
  1. Double-click "停止中控台.cmd".
  2. Move the whole folder (e.g. Documents\Console\studio-console-main) to the Recycle Bin.
     The Console's own settings, data and job history all live inside it (the 資料 "data" subfolder) and go with it.
  3. A few files stay in your user folder (C:\Users\<your name>). Claude Code and GitHub CLI wrote them:
     .claude.json and the .claude folder: Claude Code's settings, backups and sign-in, plus the conversations from
     the jobs you ran. If you still use Claude Code, keep them; deleting them signs you out.
     AppData\Local\GitHub CLI\device-id: only if GitHub CLI is installed.
     Leaving them there does no harm.
  4. Python and Claude Code are separate installs the Console never touches; remove them from Windows
     Settings -> Apps if you no longer need them.
  To reinstall: delete the folder and start again from step 2.

Safety
  The Console only listens on this computer (127.0.0.1); other computers can't connect.
  Claude can only read and write the folders you added under "Project folders".

Status
  This edition has not yet been test-installed by a real person on a clean PC. If it won't install or something looks
  wrong, copy the last few lines of the black window and report them.
