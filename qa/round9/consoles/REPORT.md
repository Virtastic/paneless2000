# consoles: report of round 9

Test machine: trial15 live, 1x; the new windows also at 2x. `MAP.tsv` has 199 lines: 177 consoles, 22 xubuntu.
consoles: 75 works, 16 partial, 33 missing, 21 greyed, 5 impossible, 7 n/a, 20 untested. xubuntu: 11 works, 3 partial, 3 missing, 4 n/a, 1 untested.
**Not tested: an installed machine.** The live system never asks for a password, so the question itself was not seen for the new actions.

## What was broken and works now
| What the user met | Before | Now | Proof |
|---|---|---|---|
| Backup Wizard | ran through and never wrote a file | writes the backup | file on disk, 260 files |
| Restore Wizard | did nothing unless a file was marked by hand | takes the backup there is | deleted file back, same MD5 |
| Schedule a backup | time and days not checked | runs at its minute | timer ran, file written |
| Scheduled Task Wizard | typed time was lost, a space pressed Next; list full of foreign programs | time field has the keyboard; list = Start menu | Character Map opened at its minute |
| Scheduled task, Run | showed an internal name | `C:\WINNT\system32\charmap.exe`; takes `calc.exe` | changed, saved, run, deleted |
| Registry Editor, right-click | the code stopped with an error, no menu | both menus open | seen |
| Services, Pause and Resume | refused | work, with the password | systemd: frozen, running |
| Event Viewer, Services: Apply | never went grey after saving | does | seen |
| Enter in property sheets | switched a check box | presses OK | used in every test |
| System Information, Software Environment | names and paths of the new system, empty startup list | Windows names | all pages read |

## New
- **Local Security Policy** (secpol.msc, Administrative Tools). Real values from login.defs, PAM, polkit, the kernel, the logon screen. Only three
  logon screen settings can be changed. One of them is proven (last user name, on and off). Everything else is look only, on purpose.
- **Certificates** (certmgr.msc): the 121 trusted roots, open, export. No import, on purpose.
- **DirectX Diagnostic Tool**, **File Signature Verification** (checks 29,884 files against their packages), **Dr. Watson** (log of crashes).
- Event Viewer: real .evt files (save, open), log size, new log view, filter and find boxes from the CD's layouts.
- Services: Recovery page. Task Manager: Select Columns, Set Affinity. Registry Editor: Favorites. System Information: Tools menu, save as text.
- Every console: Choose Columns, icon views, first letters find a row, the keyboard stays on the row after a refresh.
- Run names: secpol.msc, certmgr.msc, msinfo32.msc, dxdiag, sigverif, drwtsn32, taskman.

## Missing, and why
- Component Services, WMI Control, regedt32's hives, Removable Storage: nothing real could stand behind them.
- Data Sources (ODBC): no program here uses it. Telnet Server Administration: would need an insecure server.
- gpedit, Security Templates, mmc with own consoles: big, and mostly fakes.
- verifier: can stop the computer. syskey: disk encryption is chosen at set-up.
- Small ones worth doing: Print, Find and the Basic and Advanced views in System Information; Print in Device Manager.
- Scheduled tasks and backups run only while the user is logged on. Windows ran them always. The wizard does not say so.

## Not tested (20 lines in MAP.tsv), the ones that matter
Tasks at start, at log on, when idle; End Process Tree; Safe Mode other than "with Networking"; Last Known Good; backup types; USB power pages;
renaming a user; .evt files in a real Windows; the changed settings on the logon screen itself.

## Decisions for the owner
1. **Password rules.** Complexity and length need `libpam-pwquality` (about 50 KB, plus its library). Then Password Policy could be changeable for new
   passwords only. Lockout after wrong passwords (`pam_faillock`, already there) can lock the owner out: I advise against it.
2. **Clear all Events** also clears the Security Log (all logs are one journal). The brief wants that greyed. It was there before, asks for the password,
   and I left it. Grey it, or keep it?
3. **Message at logon** (legal notice): the logon screen would need a new box. Worth it only if wanted.

## For others
- controlpanel: Users and Passwords > Advanced "Require users to press Ctrl-Alt-Delete" is not connected. The helper's
  `logon-setting require-ctrl-alt-del` could do it.
- cpl2 `w2kdlg.dialog`: Enter in a field does not press the default button, in every dialog made with it. `tpl.py` shows the repair.
- shellnet: the left pane of Administrative Tools does not show the comment of the chosen shortcut.
- cmdline and programs both add `hypertrm`, `narrator`, `sndvol32` to programs.txt: after both patches the names are there twice.
- Many of Ubuntu's own .desktop files still count as "to be shown" (BleachBit as root, Gigolo, Blueman, Hardinfo, Disks). Any list made from all
  programs, for example Open With, can show them. The task wizard now takes the Start menu instead.
- Event Viewer sources of one kind carry an instance number (`RunAsPwd_1-409...`): cosmetic, open.

One command of mine was refused by a safety check (removing test timers inside the test machine). I did not repeat it; the task was deleted in the window.
Pictures: `compare/local-security-policy.png` (beside Microsoft's), `compare/new-windows-2x.png`. For the other new windows no original picture was found;
they follow the CD's dialog layouts.
