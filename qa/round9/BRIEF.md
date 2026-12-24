# Round 9: the full function scan, both directions

User, 2026-12-23: "Do another scan for full functionality of windows 2000 and full mapping to xubuntu features to windows 2000".

Two questions, one table each area:
- **A. Windows 2000 -> ours.** Everything Windows 2000 Professional could DO: is it there, reached the same way, and does it drive the real Xubuntu system?
- **B. Xubuntu -> Windows 2000.** Everything Xubuntu can do: where does a Windows 2000 user find it? Nothing useful may be unreachable, nothing may show up as Linux.

## The yardstick is the CD, not memory
`<scratch>` = /tmp/ment2k-scratch . Read only, never copy any of it into the project:
- `<scratch>/inv/programs.tsv`: all 414 programs, consoles, control panels, screen savers of the CD (kind, file, description)
- `<scratch>/inv/help/<name>/*.htm`: the CD's own help, unpacked (182 books). Every "To do this: 1. 2. 3." page is a task a user could do: go
  through ALL task pages of the books in your area (`ntcmds` = the command reference). This is what makes the scan complete.
- `<scratch>/inv/x/`: the unpacked files (exe, cpl, msc, inf). `python3 -I -B qa/tools/menus.py FILE` prints menus; `*.inf.txt` hold the Start menu definitions.
- Server-only things (domain controller, IIS, RIS, MSMQ, cluster ...) and set-up internals: one line "not part of Professional's use" is enough.

## Already done: do not redo
Read CLAUDE.md, the three `*/REALITY.md` (cplreal, toolsreal, appsreal) and the "open" parts of the reports in `qa/round5..8`, `sweep/FOUND.md`.
A control proven there gets a row with "proven in ..." and no new test, unless later work may have broken it: then sample. Spend the time on what has no proof,
on what is open there, and on what nobody ever wrote down.

## Result: `qa/round9/<area>/MAP.tsv`, one line per function, TAB between the fields, no header
`area | function | where in Windows 2000 | source (CD file, help page) | what is behind it in Xubuntu | state | proof | note`
state is exactly one of: `works` (tried by you or proven earlier) / `partial` (say what lacks) / `missing` / `greyed` (there, honestly off) / `impossible` (no such thing in Linux or on this
hardware: say why) / `n/a` (not in Professional) / `untested`. For direction B the area is `xubuntu`, "function" is the Xubuntu feature, "where" the place in our Windows 2000.
**Never write `works` from reading code.** `untested` is a fine answer; a wrong `works` is not. The main session samples your rows.
And `REPORT.md` (at most 100 lines): what you found, ranked by what a normal user meets; before/now for what you fixed; what stays open, and why; what needs the owner's decision.
Save both as you go.

## Then fix, most useful first
Find everything first (about a third of your time), then repair what matters. A missing Windows program gets built only if something real can stand behind it. No fakes: a window that
does nothing is worse than none. What needs a new Ubuntu package: name it with its size and purpose, don't install it on this computer. Look at real Windows 2000 screenshots for everything new (`refs/`, `compare-*.png`).
Underlined letters, sizes and texts come from the CD files (dialogs and strings can be read from them).

## Rules
- CLAUDE.md's rules bind. Names on screen: Windows 2000, never MENT2K, Paneless, Linux, Ubuntu, Xfce, GNOME.
- Do NOT edit files outside `qa/round9/<area>/`. Changed files go to `qa/round9/<area>/rootfs/...` as whole files plus one unified patch per topic in `patches/`, made against the
  current tree (paths from the project root, `patch -p1 --dry-run` clean in sequence). `INTEGRATION.md`: what to do in which order, new packages, which files. Other areas work at the same time:
  a finding outside your area goes into REPORT.md under "For others", with the area's name, not into a patch.
- Test machine: ISO `/var/tmp/ment2k-build/vm/trial15.iso` (read only). The project tree is a little newer: underlined letters in about 30 texts, and marco +ment2k10 (no resize pointer under menus). Copy the project's versions of the
  files you work on into the machine first. Start it only like this, in the background, and quit it when you don't need it for more than some minutes:
  `mkdir -p <scratch>/r9-<area>/dbg; DBG=<scratch>/r9-<area>/dbg bash <scratch>/vmslot.sh <scratch>/venv/bin/python qa/smoke/interactive.py ISO --vnc <your number>` (read its header; `--hidpi` = 2x as on the
  Pixelbook: sample your new windows there too). It waits for one of 4 places: others need them. An installed machine instead of the live one (password questions, several users): ask with SendMessage to "main".
- Never touch machines, ports, processes, folders of others (VNC 5, 7, 47, 57, 58, ports 8097/8099, /var/tmp/ment2k-build, /var/tmp/ment2k-update).
- Real pointer and key events, look at the picture, then ask the system itself (not our own settings file).
- No sudo on this computer. No downloads of programs, no accounts, no real passwords, nothing of the owner's in web requests. C code is compiled with `animations/tools/broot`. No patched
  xfce4-panel, marco or xfdesktop packages: describe what is needed.
- Security stays as it is: no new sudoers entries, no polkit rule without a password, no group memberships, no passwords on command lines or in logs, nothing that weakens
  certificate, browser, sandbox or update protection. Tools that would weaken it (disabling signature checks, clearing the audit log) are greyed. Anything that erases asks, and never touches the system disk.
- Hardware changes only behind the Pixelbook check; the speaker limits stay.
- Files that must stay the same twice (`oexpress/`, `oedialogs/`, `oesweep/` and `rootfs/`): name both in INTEGRATION.md.
- `python3 -I -B` for checks, no `__pycache__` in rootfs folders, shell scripts through `bash -n`. The shell is zsh: wrap globs in `bash -c`.
- If an action is refused, leave it, don't work around it, and report it.
- Do the work yourself, no agents of your own. Your last message: at most 40 lines, counts per state, the ten most important findings, what is ready to merge.

## Added later
- Installed machine: `<scratch>/vmslot.sh bash qa/round9/installed.sh <area> <VNC number> [2x]` (final12, own copy-on-write disk in /var/tmp/ment2k-r9/<area>, `base.raw` stays untouched); VNC 66 shellnet, 67 consoles,
  68 controlpanel, 69 cmdline, 70 programs. Account `test`, password only through `"$(head -1 <scratch>/testpw)"`, never in a file, report or picture. Copy the project's current files into it first.
- Ubuntu packages inside a throwaway machine: ask main first, one by one.
