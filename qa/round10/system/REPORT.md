# system, round 10

Tried in the live image (release 5, 1280x800), on an installed machine and in a sandbox with a virtual screen. New windows also at 2x (sandbox).
`MAP.tsv`: 103 rows: every `untested` and `partial` row of cmdline and controlpanel, and 14 new ones.
**52 works, 40 partial, 6 untested, 4 n/a, 1 missing.** 39 rows that were untested or partial work now.

## The vanished taskbar
**Cause: our own logon script.** `startmenu-panel-setup` ended every first logon with `xfce4-panel -r`. The old taskbar then starts a new one before
it gives up its name on the session bus. If the old one is slow at that moment, the new one reads "already running" and ends, the old one ends as well,
and the session does not start it again (restart style "normal").
- Proven: the mechanism. With the old process held for 1.5 s the taskbar was lost in 1 of 3 tries, in the same state as in the evidence (3-7).
- Inferred: that this is what happened in the 2 lost logons. It never happened by itself while I was watching (8 undisturbed restarts, 0 lost).
- Repair (patch 01): a new user gets the finished settings from `/etc/skel`; the script restarts the taskbar only if it had to change something.
- Result: 20 of 20 first logons in the live machine and 1 of 1 on the installed one with exactly one taskbar process. The old script had three in
  2 of 2. 20 good logons alone would not prove a 2 in 80 fault gone; that the restart no longer happens does.
- `shellkeep.py` should stay: Taskbar Properties, the toolbars and "Show clock" still use `xfce4-panel -r`.
- `proposals/2010_paneless-restart-releases-name.patch` would repair the panel itself. Not built, not tested.

## Repaired or new
- **Add/Remove Programs and Windows Components never worked**: they called `pkcon`, which is not in the image. They use PackageKit directly now, with
  the same password question. Removing really tried; adding only up to the download. The window opens once, as on the CD; Sort by works by keyboard.
- **Regional Options**: Numbers, Time and Date are live and programs follow. Greyed: Currency and what nothing reads.
- **Display**: Pattern with Pattern Editor; turning the picture, with the 15 second question; same picture on all monitors.
- **Sounds > Audio > Advanced**: Speakers page. "Off" and "Pro Audio" are left out because of the Pixelbook's speaker limits.
- **Drop-down lists** in all Control Panel windows, permissions and tasks: Tab, Alt+letter, arrows, F4.
- **Mail program** in Internet Options: mail links ignored the choice.
- **runas** asked in a second window and closed without a word after a wrong password. Now as in Windows; the password goes from the keyboard
  straight to `su` or `sudo`, never through our programs.
- **`\\server\share`** in dir, copy, type, del, start and so on; pushd gives it a letter; `net use` and `net view` with Windows' errors and questions.
- Smaller: kill, netsh, net user /random, net start w32time, cscript, msiexec, print job names, "Show My Documents on the Desktop", the Internet Explorer
  icon, Magnifier starts once, List Fonts By Similarity (its limits are my own choice), Users > Advanced opens Local Users and Groups.

## Tried and right
Printing to a file printer from commands, Notepad and the printer's pages, the queue with all its commands; pointers, left-handed mouse; StickyKeys and
ToggleKeys tones and Narrator (recorded); Magnifier; Scheduled Task on the minute; hardware wizard; Internet Options; Like Current Folder and Reset;
log off, wrong password, stand by, waking, shutting down.

## Not done
- Untested: standby at critical battery, brightness, Bluetooth, audio CD, camera and blank disc (no such hardware here), `recover` (no damaged disk),
  the menu editor (shell area). Nothing was tried on a real Pixelbook, nor a first logon at 2x.
- msiexec: stopped at the license page of the Support Tools; accepting it is not mine to do. My script had pressed Alt+A for "I Agree" before I saw
  that; it had no effect and nothing was installed.
- cmd's AutoRun: missing, our Registry Editor has no such key. net send: there is no Messenger service.
- Audio Advanced: the test card has one profile, so a change was only tried with a stand-in.

## For the owner to decide
Programs with a window cannot run as **another** user (`runas /user:anna notepad`): "Access is denied" instead of ending silently as before. Allowing it
would let that user's programs read this desktop's screen and keys. Administrator works.

## For others
- **shell**: `net use` was rewritten twice, see INTEGRATION.md. File Types > Create New Extension ignores Enter (your patch 03 has it).
- **look**: `look/rootfs` has a whole `w2kdlg.py`; copied after the patches it undoes patch 03.
- **programs**: one hunk of 03-address-book lands with an offset of -382 lines after shell.
- **build**: `chroot-setup.sh:435` hides that `packagekit-tools` could not be installed.
- **Not changed yet to the regional formats**: paneless-cpl's old pages, Media Player, Imaging, WordPad, dxdiag, setup wizard, Windows Update.
- A task that starts the Address Book opens Outlook Express and the Internet Connection Wizard as well.
