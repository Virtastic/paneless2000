# Round 5: a working day on trial6.iso (independent test, 13:07-14:00)

Image: trial6.iso, live session, own VM, 1280x800 and once 2400x1600 (2x). "Seen" = how often I reproduced it.
"Win2K" describes behaviour from memory unless a reference is named: I ran no side-by-side with real screenshots.

## A: breaks work or loses data

| # | How to reach it | What happens | Windows 2000 | Seen | Shot | File | Patch |
|---|---|---|---|---|---|---|---|
| A1 | Explorer: F2 on a file, or click in the Address bar; press Ctrl+C / X / V / A / Z | The keys act on the selected FILES, not on the text. Ctrl+C, Ctrl+V in the Address bar made file copies; Ctrl+Z while renaming undid an earlier rename | They edit the text | 2x each place | rename-box-keys, address-bar-keys | explorer/.../explorer.py `_win_key` l.1785 | 01 |
| A2 | Double-click a folder on the desktop while Explorer is already running, then type or press Delete | The new window opens without the focus. The keys go to the desktop, where that folder is still selected | New window is active | 4x+ | - | explorer.py `_on_fm1` l.2402, `_focus_new_windows` l.2421 | 01 |

## B: clearly not Windows 2000

| # | How to reach it | What happens | Windows 2000 | Seen | Shot | File | Patch |
|---|---|---|---|---|---|---|---|
| B1 | Live session: plug in a FAT stick, My Computer, open Removable Disk (F:) | "F:\ is not accessible. The volume does not contain a recognized file system", though the stick is good. No stick can be read before installing | Opens the stick | 2x, two boots | usb-not-accessible-live, usb-not-accessible-2x | `/run/udev/rules.d/10-udisks-inhibit.rules` sets UDISKS_IGNORE on every disk. With the rule removed the stick opens. Probably written by the installer's server (subiquity), which runs from boot; not traced. Installed system not tested | - |
| B2 | IE: click a link to setup.zip (or type its address) | Saved into My Documents with no box and no sign; a second time as setup(1).zip | File Download box, Save As, progress | 3x | ie-silent-download | ie5.sys.mjs l.200. The tree already sets "always ask" there; check it on the next image | - |
| B3 | IE: File, Edit, View, Tools, Help menus; right-click in a page | Firefox's own items: New Private Window, New Container Tab, Quit, About Firefox, Troubleshoot Mode, Take Screenshot, Inspect, "Mini Window Beta" | IE5 menus | 1x | ie-file-menu, ie-other-menus, ie-context-menu | ie5.sys.mjs (oesweep is working on it) | - |
| B4 | IE: Ctrl+F; Ctrl+P; a page's alert() | Find bar at the bottom; purple print page with "Save to PDF"; purple rounded box | Find box, Print box, grey message box | 1x | ie-find, ie-print, ie-alert | same | - |
| B5 | Word or Excel: type, Alt+F4 | "Save Document?" with Save / Cancel / Don't Save. N, D and Alt+D do nothing | "Do you want to save the changes..." Yes / No / Cancel | Word and Excel | word-close-question | LibreOffice strings / .ui file | - |
| B6 | Word: File > Print, Tools > Options; Excel: Ctrl+F | LibreOffice dialogs: "Microsoft Office Writer", "ODF Cryptography", "OpenPGP", "Basic IDE", blue "Search key not found" bar | Office 2000 dialogs | 1x each | word-print, word-options, excel-find | LibreOffice .ui files | - |
| B7 | Right-click Start | Taskbar menu | Open, Explore, Search..., Open All Users, Explore All Users | 2x | start-button-rightclick | tray/xfce4-panel/2004_paneless-taskbar-menu.patch | - |
| B8 | Right-click a Quick Launch icon | Taskbar menu | The shortcut's own menu | 2x | quicklaunch-rightclick | same | - |
| B9 | Minimize any window | Its taskbar button turns grey, icon and text | Looks normal | 2x | taskbar-minimized-grey | theme-fixes/.../paneless-fixes.css l.220. `-XfceTasklist-minimized-icon-lucency: 100` fixes the icon (tried in the VM); the text stays grey, cause not found | - |
| B10 | F1 in Calculator, Paint, Character Map, Notepad, Registry Editor, Task Manager, cmd | Nothing | Help opens (not in cmd) | 2x | - | accessories/.../w2k/calc.py, mspaint.py, charmap.py | 03 (first three only) |
| B11 | Calculator, scientific: Alt+H | Ticks "Hyp" instead of opening Help | Help menu | 1x | - | calc.py `on_key` | 03 |
| B12 | Save As, name `a:b.txt` | File is made. A FAT stick or Windows cannot hold that name | Refused as invalid | 2x | - | filedlg/.../opensave.py `on_ok` | 04 (message wording from memory) |
| B13 | cmd: type something, Esc; or F7 | Esc does not clear the line; F7 types "~" | Esc clears; F7 lists the history | 1x | cmd-esc-f7 | cmd/.../cmdrc l.48 | 02 (no F7 list) |
| B14 | Plug in a stick, type `F:\` in the Address bar before opening it | "Cannot find 'F:\'". Works after a double-click on the drive | Opens the drive | 2x | address-F-not-found | explorer.py l.855/866: drive is not mounted first | - |
| B15 | Set a light picture as wallpaper, look at icons on it | White label without background: the folder's name cannot be read | Label has the desktop colour behind it | seen throughout, one wallpaper | desktop-label-on-white | theme-fixes/.../paneless-fixes.css l.213 `.label` | - |
| B16 | Details view: right-click a column header | Sorts | Column menu | 1x | - | explorer/.../views.py l.1012 / 1118 | - |
| B17 | Start the system, look at the desktop | On one of three boots the icons were in the wrong order: Setup, My Documents, Recycle Bin, My Network Places, My Computer, IE | My Documents, My Computer, My Network Places, Recycle Bin, IE | 1 of 3 boots | hidpi-icon-order | theme-fixes/.../desktop-icon-order: probably a race, it waits at most 5 s for xfdesktop to quit | - |

## C: small

1. New menu: the first letter does not pick items without an underlined letter ("t" for Text Document).
2. After an invalid name the rename box does not reopen.
3. A click in the Address bar does not select the whole address.
4. Icon names break with a hyphen ("longlonglonglo-ng").
5. Recycle Bin, File menu with items selected: Open, Send To, Rename. The right-click menu is correct.
6. Save As preselects only "*" of "*.txt".
7. Help window is titled "Windows 2000", not after the program. The Notepad topic says "Linux programs expect ANSI or UTF-8".
8. Word: save box titled "Save"; type "Word 97-2003 (.doc)"; font size "12 pt"; reopened .doc shows style "Normal1".
9. cmd keeps the history of earlier sessions.
10. An empty folder `thunderbird` appears in the home folder once Outlook Express has run.
11. Outlook Express Options: "This application is NOT the default Mail handler".
12. "xubuntu" shows in every path and logon box; account "installer" in Users and Passwords (live session).
13. Buttons, lists and boxes in web pages look modern (rounded).
14. Lock Computer: about 4 s of black screen before "Computer Locked" (seen 2x, lock-black).

## Worked

- Desktop and files: new folder, rename, odd names, drag, undo, delete, restore, properties, details sort.
- Notepad: type, find, print box, save, close question. Calculator sums. Paint: draw, save, set as wallpaper.
- Word: write, save .doc, reopen. Excel: formula, save .xls. IE: pages, new window, Internet Options.
- Outlook Express: first start, menus, Options. No mail was sent or received: no account.
- All 23 Control Panel items open. Only opened: no setting was changed and applied.
- Start menu by keyboard, taskbar and clock menus, Alt+Tab, Win+D, Win+M, Task Manager.
- cmd: dir, cd, copy, type, find, ren, del, ipconfig, mark and copy.
- Own .deb: installed by wizard, removed in Add/Remove Programs (dpkg confirms). Broken .deb: proper error.
- USB stick, with the installer's udev rule removed by hand (see B1): open, "not enough free disk space" on an 80 MB file, stop from the tray, "can now be safely removed".
- Lock and unlock (blank password). Shut Down from the Start menu: off in 12 s.
- 2x: desktop, Start menu, Control Panel, cmd, Word, IE, Outlook Express, Calculator, Paint, Help, Save As. Nothing blurry, tiny or cut off.

## Not reached

WordPad, PowerPoint, Character Map paste, address book, IE favorites / history / full screen / view source; changing and
applying Control Panel settings; add or remove a user; screen saver; taskbar move, resize, auto-hide; log off and on; running a
search; Send To, right-drag, Create Shortcut; context-menu key; installed system (live only); comparison with real screenshots.

## Patches

All four pass `patch -p1 --dry-run` against the current tree. 01 and 02 were tested in the 1x VM, 03 and 04 in the 2x VM.
With 03, F1 opened Help in Calculator, Paint and Character Map, and Alt+H opened the Help menu in scientific mode.

Rows marked 1x were not reproduced a second time, so treat them as likely, not certain: B3, B4, B6, B11, B13, B16, B17 and
the C list except no. 14.
