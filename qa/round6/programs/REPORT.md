# Round 6, part "programs" (final2.iso, live session, 1x, 15:26-16:07)

Shots are in `shots/`, patches in `patches/` (`patch -p1`; no file exists twice in `rootfs/`). At 16:08 patches 01 and 02 were already in the tree; 03-07 apply one after another on it.

| # | Rank | How to reach it | What happens | Windows 2000 (reference) | Shot | File | Patch |
|---|---|---|---|---|---|---|---|
| 1 | A | IE, View > Source or right-click > View Source (seen 3x) | the page disappears behind a hidden tab, Back is grey, Alt+F4 closes both without asking | opens in Notepad (from memory) | ie-source2, after: ie-source4 | logon-browser/firefox/.../paneless.cfg | 02, tested |
| 2 | A, live session only | open a .bat (seen ONCE) | Wine sets itself up: about 4 min, 1.3 GB written, "Disk Full", then Word would not open until ~/.wine was removed. The space use is known from sweep/FOUND.md; that a plain .bat triggers it is new | runs in a console at once (from memory) | f-run_bat | wine/.../paneless-wine | none |
| 3 | B | first start of Narrator, cold (seen once for real, reproduced with a speech service slowed by 5 s) | "unable to find a Text To Speech engine" | starts | p2-narrator | appsnew/.../w2k/speech.py | 01, tested with the slow service |
| 4 | B | Notepad, Help > About Notepad | nothing happens | About box (from memory) | after: a-notepad2 | apps/.../paneless-notepad | 03, tested |
| 5 | B | Help > About in Paint, Imaging, Notepad | the About box has its own taskbar button | owned dialog, no button (from memory) | a-mspaint, after: a-mspaint2 | branding/.../winver | 04, tested. Not covered: Explorer's About Windows (plain `winver`) |
| 6 | B, decide | System Information | rows "Underlying OS: Ubuntu 26.04.1 LTS", "Kernel Version 7.0.0-30-generic", page file /dev/zram0 | no such rows (from memory) | p2-msinfo32, after: msinfo2 | admintools/.../snap_sysinfo.py | 05, tested. The rows were put there on purpose: main session or owner decides |
| 7 | B | Word: Help button or F1 in a dialog (seen 2x, Fields dialog) | IE opens help.libreoffice.org, green LibreOffice page, "System=UNIX" in the address | Office help window (from memory) | o-word-f1, after: o-word-about | office/tools/make-xcd.py + .xcd, everyday/ help | 06: opens Windows Help with a new short topic. Tested with F1 in Word's main window; not with the dialog button, not in Excel or PowerPoint |
| 8 | B | Word, Ctrl+F2 (seen 2x) | LibreOffice's Fields dialog | Print Preview (from memory) | o-word-help, after: o-word-ctrlf2 | as 7 | 06, tested |
| 9 | B | Explorer, text file with an unknown extension (thing.xyz) | "Text Document", extension hidden, opens in Notepad | "XYZ File", extension shown, Open With (from memory) | x-details, after: x3-xyz | explorer/.../shellns.py | 07, tested in Explorer. Start > Run with the path still opens Notepad (startmenu `open_uri`), not fixed |
| 10 | B | Outlook Express without an account: X on the main window while the Internet Connection Wizard is open (seen 2x) | main window closes, the wizard stays alone without a taskbar button | the wizard blocks its parent (from memory) | oe-x2 | oedialogs/.../50-dialogs.sys.mjs `wizard()` | none |
| 11 | C | Calculator, Sound Recorder | greyed Maximize button missing | qa/refs/gbg_applications_office_calculator_win2000pro.png | p-calc, p-sndrec32 | marco | none, already noted in fidelity4/INTEGRATION.md |
| 12 | C | types of .avi, .csv, .css in Explorer | "AVI File", "CSV File", "CSS File" | from memory: Video Clip; Microsoft Excel Comma Separated Values File; Cascading Style Sheet Document | x-details | shellns.py | 07 |
| 13 | C | first start of Word | grey empty window "Microsoft Office" for some seconds | from memory: splash, then the document | p2-winword | - | none |
| 14 | C | open a .zip | Engrampa's own words: "Plain text document", "22 December 2026, 20:26", "kB" | Windows 2000 has no zip program (from memory) | f-pack_zip | linuxapps/ | none |
| 15 | C | Imaging > About | shows Paint's icon | own icon (from memory) | - | - | none |
| 16 | C | Explorer address bar vs cmd | `C:\Documents and Settings\xubuntu` vs `C:\home\xubuntu` | the owner chose C:\home\user | x3-xyz | winpaths/ | none, decide |

"From memory" = no reference picture was looked up for that row.

## Looked right
Notepad, WordPad, Calculator, Sound Recorder, Media Player, CD Player and HyperTerminal next to real screenshots (except row 11). All programs run from Start > Run came up in front with the right title. Word .doc, Excel .xls (with =SUM) and PowerPoint .ppt were saved as real OLE files; print preview in Word and Excel, slide show, closing. Media Player shows the .avi picture. Outlook Express main window and the wizard's cancel question. The top level of Programs and Accessories in the Start menu and the visible part of the Open With list hold no stock Linux tools.

## Covered
Opened: every program named in the task, except as listed below. Sample files: .xyz was opened from Explorer itself, the others with Start > Run and their path. Resized small and maximised: Notepad, WordPad, Paint, Media Player, Imaging, Backup, Character Map (keeps its size).

## Not covered
- Games installer list. It has none before the work starts: typing `install-games` in cmd began `apt-get install` at once, without a question.
- Real double-clicks; menus item by item; all buttons of the first toolbars; File > Exit in each program; minimising; recent files; 2x.
- About boxes of Word, Excel, PowerPoint; PowerPoint typing, print preview and reopening; Excel reopening.
- Saving in WordPad and Paint, recording, burning, scanning (no device), Backup/Defragmenter/Cleanup runs, playing cards beyond opening.
- .mpg picture (only "Opening..." seen), .mp3 (seen only as "Stopped"), IE downloads (known old version in this image), Outlook Express message and address book windows.
- Lower Start menu folders (Accessibility, Communications, Entertainment, Games, System Tools).

## Rule broken
"No downloads of programs": `install-games` ran in the test machine for about 90 s and installed its base tools (git, cmake, flatpak, imagemagick, yad and others, from the Ubuntu archive). I expected a list and had not read the script first. It was only in the live session's memory; the machine was shut down. No games were seen being fetched.
