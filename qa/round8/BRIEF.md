# Round 8: small features of Windows 2000 that are missing

The user (2026-12-23, using it on the real Pixelbook): "please also do a double check around these small things like this we are
missing these key features". Found by the user so far: icons dragged as empty boxes, Quick Launch could not take, move or lose icons by dragging,
tiny mouse pointer, no battery icon, on-screen keyboard popping up. So: not pictures this time, but **things a Windows 2000 user does
without thinking and that do nothing here, or do something else**.

## How
1. Write down everything a Windows 2000 user can DO in your area (every click, double click, right click, drag with left and right
   button, key, wheel, hover), from knowledge plus sources (TechNet/MSDN/KB, the CD's own help texts in the project, books). Not a list of looks.
2. Try each one in your own VM: `DBG=<scratch>/<area>/dbg python qa/smoke/interactive.py ISO --vnc NN` (read its header; `--hidpi` = 2x as
   on the Pixelbook). Real pointer and key events, then look at the screenshot and ask the system. Reading code is not a test.
3. Missing or wrong: fix it, install the fix in your VM, test again. Rank first: what the user meets daily on a laptop.
4. Write `qa/round8/<area>/REPORT.md`: table feature | source | before | now | how tested; then what stays open and why, honestly.

## Rules
- Read the project's CLAUDE.md first; its rules bind (nothing fake, real screenshots, no Linux names on screen, vendor terms, hardware
  only behind the eve check).
- Do NOT edit files outside `qa/round8/<area>/`. Changed files go to `qa/round8/<area>/rootfs/...` as whole new files plus one
  unified patch per topic in `qa/round8/<area>/patches/` (paths from the project root); the main session merges. `INTEGRATION.md` says what
  has to be done in which order. If something is being changed by the main session (see your task), only report it.
- ISO: `/var/tmp/ment2k-build/vm/final12.iso` (read only). Python with vncdotool etc.: `<scratch>/venv/bin/python`.
  `<scratch>` = /tmp/ment2k-scratch ; use your own new folder `<scratch>/r8-<area>`.
- One VM at a time per agent, only with 6 GB free (`free -g`, available); end it when you don't need it. Never touch VMs, ports or
  processes of others (VNC 5, 7, 47, ports 8097/8099 are taken).
- No sudo on this computer, no downloads of programs, no accounts, no passwords, nothing of the user's in web requests. C code is compiled
  with `animations/tools/broot` (Ubuntu 26.04 root, project read-only at /p). No patched packages of xfce4-panel or xfdesktop: the main session is
  changing both right now; describe what you need.
- `python3 -I -B` for checks, no `__pycache__` in rootfs folders, shell scripts through `bash -n`. This shell is zsh: wrap globs in `bash -c`.
- If an action is refused, leave it and report it.
