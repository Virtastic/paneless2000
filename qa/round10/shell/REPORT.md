# Round 10, area "shell": Explorer, desktop, taskbar, search, drives, sharing

Tried with real pointer and key events on final16 with these files copied in: live at 1x and 2x, an installed machine at 1x, and the two
together on one network cable. Rows with state and proof: `MAP.tsv` (42: 35 works, 5 partial, 2 greyed). How to merge: `INTEGRATION.md`.

## New
| What | Notes |
|---|---|
| Icons stay where they are dropped inside folders; Auto Arrange, Line Up Icons, arrow keys | kept per folder, also after log off |
| Run as... | Shift+right click, as in Windows; also "Run as different user" of a shortcut |
| Open With: menu of programs used before | Explorer and desktop |
| File Types: New, Advanced (actions, default action, own name, always show extension) | per user |
| Search is a bar of Explorer, results are real files; Save Search (.fnd) | before: a window of its own |
| Favorites bar | |
| Recycle Bin Properties from the CD's templates, one page per hard disk | "Configure drives independently" had no effect before |
| CD with autorun.inf: AutoPlay is the bold entry and the double click | discs are made ready when put in |
| Taskbar Properties: Add... (three pages, New Folder) and Remove... (tree) from the CD's windows | before: one home-made page, a flat list |

## Repaired
- `net use`, `net view`, `ping` did not find our own computers by name (error 53). `net use` showed raw login questions of the tool below and
  called a wrong password "path not found". `copy` and `xcopy` to a network drive said "Access is denied" although the file had arrived.
- Files opened from a folder or the desktop were missing in Start > Documents and in the History bar.
- Up to 2 seconds of changes (view, icon positions) were lost when logging off at once.
- Enter in text fields and on check boxes presses OK (GTK3 programs). Esc closes one menu after the other, letters find entries without an
  underlined letter. The same letter again goes on to the next name in file lists and the Folders tree.
- Underlined letter of "Auto hide"; Undo of a paste; Explorer menus that were out of date after a change.

## Partial, greyed, not tried
1. **Nothing starts by itself when a CD goes in** (owner decision, below); label and icon given by autorun.inf are not shown.
2. Greyed: Customize Toolbar, Links, Radio, Tip of the Day (their windows are in browselc.dll, comctl32.dll and shdoclc.dll, not unpacked in
   the CD data here); the size slider of the Recycle Bin.
3. History bar: By Site, Most Visited and a search with a hit not tried. Fonts folder: see "For others". Address bar: what Windows shows for an
   ordinary folder with "full path" off is not sourced; neither is Auto Arrange in a new folder (off here).
4. Not tried: Change Icon, Browse and the question for an extension in use in File Types; .exe with Run as...; `net view \\name`; Enter in combo
   fields; People and Internet in Search; sftp, FTP, NFS; connection wizards; account lockout; BitLocker, btrfs, phones (MTP); mobile broadband.
5. The hand test of Personalized Menus used usage records aged by hand, not days of use.

## For the owner to decide
- Start the program of a CD by itself, as Windows 2000 did? It would run whatever is on the disc without a question. Left out.
- Recycle Bin size: Windows deletes the oldest files silently at the limit. Left out.

## For others
- programs: opening a .txt file with Microsoft Excel (Open With) opens a Word window. `search_people` in `search.py` is unchanged.
- consoles: Disk Defragmenter shows the file system "OVERLAY" on the live system.
- controlpanel (Fonts): "List Fonts By Similarity" is missing, Small Icons and Thumbnails are there although Windows has not got them.
- look: in the small folder trees (Browse for Folder, Add..., Remove...) the selection covers the whole row and hides the minus sign.
- installer: while setup is on the live desktop, its lock on drives makes other CDs "not accessible", with a message about the file system.
- system: Win+L took more than 4 seconds to show the lock window on the test machine.

## About the test
- My test script typed the password of the throwaway account `test` at a visible prompt of the live test machine once, because `net use` had
  failed before asking. The three scratch pictures showing it are deleted, that machine is gone, no file here contains it. It also stands in
  the session's own record of that picture. Change it if that account's password is used anywhere else.
- Clearing a scratch folder was refused by the safety check; left as it was.
