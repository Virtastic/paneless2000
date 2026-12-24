# Round 10: close what the function scan left open

The owner's goal: indistinguishable from Windows 2000 in use, 1:1 wherever possible, real Xubuntu behind it. Round 9 counted 57 missing, 78 partial, 68 greyed, 69 untested functions of 640.
Release 5 (final16) carries all of round 9's repairs. This round closes what can really work and proves what nobody tried.

`qa/round9/BRIEF.md` applies in full (yardstick = the CD, no fakes, security rules, no agents of your own, no sudo here, no program downloads), with these changes:
- Your folder is `qa/round10/<area>/` with `patches/`, `rootfs/`, `REPORT.md` (at most 80 lines), `INTEGRATION.md`, `MAP.tsv`. Edit nothing outside it.
- `MAP.tsv` holds the rows of `qa/round9/*/MAP.tsv` you worked on, same format, with the state as it is NOW, plus rows for what you newly found. Never `works` without having tried it.
- The project tree is the truth and equals release 5. New icon files belong to `apps2/rootfs`, never to `icons/rootfs` (nothing reads that). Name for every new file the module it goes to.
- Test machines: live `/var/tmp/ment2k-build/vm/final16.iso`; installed `<scratch>/vmslot.sh bash qa/round10/installed.sh <area> <VNC> [2x]`, both only through `<scratch>/vmslot.sh` (4 places for all of you: quit yours when idle).
  VNC numbers, installed / live: programs 61/71, consoles 62/72, shell 63/73, system 64/74, look 65/75. Folders of others and /var/tmp/ment2k-build, ment2k-update stay untouched.
- Disk space is short (about 60 GB for everyone): no copies of ISOs or disks beyond your one machine; delete your own disk.raw at the end by its literal path. If that is refused, leave it and say so.
- What a user meets often comes first. Leave out what the owner must decide (below), and what cannot be real.
- The owner decides, so do not build: Fax and Phone Dialer packages, NetMeeting, Hibernate, Ctrl+Alt+Del before logon, password rules, EFS, VPN server, domain join, quota, Briefcase.
- Try every new window at 1x and 2x, compare it with a real screenshot or the CD's dialog template, and keep one picture of each in `screenshots/` (no passwords, no real names).

## Areas
- **programs**: Accessibility Wizard (all pages, real settings), Private Character Editor if a real font file can come out of it, System Configuration Editor (sysedit), Internet Explorer Page Setup, .mht archives,
  Scraps, Synchronize, Address Book on its own, Search For People, FreeCell -1/-2, DVD Player, Imaging send, Office's Options. The three game icons that are not the originals (warcraft2, civ2, homm3): look for
  pictures of the original 32x32 icons on the web (pictures only, never an .exe, archive or game file); note source and size in the way of `games/icons/SOURCES.md`; if there is none, say so.
- **consoles**: MMC with own consoles and Add/Remove Snap-in, Favorites, Taskpads; msinfo32 (save, open, find, print, basic/advanced); Device Manager print and USB pages; Disk Management (Change Drive Letter, Rescan, View);
  Backup (types, options, system state); Local Users profile page; Event Viewer; gpedit.msc with exactly those policies that really act here; Component Services/ODBC/WMI only if something real stands behind; System >
  Advanced (startup and recovery, user profiles); Scheduled Tasks triggers and options.
- **shell**: Explorer, desktop, taskbar, Folder Options, Recycle Bin, Search, file types, Run as... in context menus, Customize, Explorer toolbars, free icon positions and Auto Arrange inside folders, folder views, History,
  Fonts folder, drives (Tools page), sharing and `net use` against a second test machine, connection wizards, autorun, lock and unlock.
- **system**: every `untested` or `partial` row of cmdline and controlpanel, printing with a file printer, sounds, keyboard, mouse, regional formats, display (Pattern, monitors), power, Magnifier and Narrator, Add/Remove Programs and
  Windows Components, the first-logon and logoff paths. Also: xfce4-panel vanished in about 2 of 80 first logons (CLAUDE.md, "Shell comes back by itself"): find the cause in the panel's source and the logon scripts.
- **look**: no functions. Measure how close the screens are: pick the 60 windows, menus and states a user meets most, find a real Windows 2000 screenshot for each (`refs/` folders hold 860 pictures; the web for the rest, pictures only),
  put ours in the same state and size, and compare pixel by pixel: position and size of every part, text, underlines, colours, icons, spacing. One table: window, reference (source), difference in numbers, what differs, fixable or not.
  Fix what differs. A difference that comes from different contents (names, sizes, dates) is not one. Say plainly for which windows no real picture exists.
