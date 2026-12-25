# Windows programs: as close to flawless as possible

Asked for by the user on 2026-12-24: "build a massive plan, then execute it where we make sure we cover windows app and get as close to
flawless as possible with it". Goal: double-click an `.exe` or `.msi`, install it, use it, remove it, and never see that Linux or Wine is underneath.

**Honest limit.** Wine cannot run everything: copy protection, anti-cheat, own drivers and some new programs fail. The measure is therefore not
"every program runs" but: what can run, runs and looks right; what cannot run says so in Windows 2000's own words. Nothing fails silently.

Fixes go into release 9 / update 9. Release 8 is not held up by this.

## Where we start (release 8)
Works, but proven only with small programs of our own: double-click, Run, cmd; "Please wait" box; `C:\Program Files`; Start menu entries; Add/Remove
Programs; Win2K look of message boxes, Open/Save, Browse, About, crash box; .NET (Mono) and embedded web pages (Gecko); 32-bit without i386 packages.

Never tried: a real installer. Never checked: whether Windows programs and the rest of the desktop work *together*.

## Workstreams
Each has its own folder here, its own machine, and a `TABLE.tsv` (what, expected on Windows 2000, seen, state, proof). A row is only "works" with a picture
or a measured result from a machine that was installed from the release image.

### 1. `real/` Real programs, whole life
7-Zip, Notepad++, PuTTY (.msi), IrfanView, VLC (approved by the user; official files, checksums compared; never shipped in the image).
For each: icon in Explorer and on the desktop, double-click, every installer page, folder and shortcut choices, Finish > Run, Start menu, desktop shortcut,
first start, every menu once, Open/Save, print, settings kept after restart, file types it claims open by double-click in Explorer, right-click entries,
tray icon, taskbar button and Alt+Tab, second start, Repair/Change, Remove, nothing left behind. At 1x and at 2x (2400x1600).

### 2. `desktop/` Windows programs and the desktop as one system
- File types a program registers: double-click in Explorer, icon, type name, Open With, File Types page; given back after Remove
- Documents opened *from* a Windows program: .doc in Word, .txt in Notepad, web and mail addresses in Internet Explorer and Outlook Express
- Drag and drop and the clipboard both ways: files, text, pictures (Explorer, desktop, WordPad, Paint)
- Tray icons, balloons, taskbar flashing, always on top, full screen, minimized start, second start brings the first window back
- Start with Windows (Run keys, Startup folder), RunOnce, "You must restart your computer" really asks and restarts, then finishes the installation
- Drives, folders and names the same as in Explorer: C:, D: (CD), A:, sticks, network drives, no Z:, My Documents, Desktop
- Task Manager lists the programs under their own names and End Task / End Process works; log off and shut down ask a program with unsaved work
- Printing, default printer, sound, fonts and screen savers that an installer adds, `.reg`, `.hlp`, `.chm`, `.cpl`, `.scr`, `.inf`, `.lnk`, `.url`

### 3. `installers/` Every kind of installer
NSIS, MSI with all pages (Typical/Custom/Complete, progress, rollback, repair, change, remove, upgrade over an older version), self-extracting cabinets,
bootstrappers that start a second installer, 16-bit stubs, installers that need administrator rights, a version check, a restart, a missing runtime
(VB6, MFC, .NET), a second CD, a read-only folder, no room, and Cancel at every point. Two installations at once.

### 4. `traces/` Nothing says Wine or Linux
Search every text, title, icon, version block, registry value, folder name, environment variable and error path that a program or its user can meet, in
all of Wine's files, not only the ten we rebuilt. Fix in `winelook/` (one patch set, one package). Includes .NET's beige windows, `iexplore`'s title,
Look in's extra drives, `C:\users`, the crash box, debugger, winecfg, regedit, Notepad and Task Manager of Wine: open ours instead.

### 5. `look/` Controls pixel by pixel
Every common control (buttons, lists, trees, tabs, sliders, progress, toolbars, status bars, calendars, combo boxes, scroll bars, property sheets,
wizards, tooltips, menus with letters, .NET controls) in our own test window against real Windows 2000 pictures, at 1x and 2x, plus mouse and keyboard
behaviour (Tab, Alt letters, type-ahead, wheel, focus dots).

### 6. `engine/` What decides whether a program runs
- 256 colours, 640x480 and full-screen changes without wrecking the desktop; DirectDraw, Direct3D, OpenGL, video, sound
- DOS and 16-bit programs: what can be done, and the right message for the rest
- Compatibility page as in Windows 2000 SP2 and later (Windows 95/98/NT 4 per program); start in 256 colours / 640x480
- Hung and crashing programs; low memory; disk full; long names, odd letters in the user name; two users at once
- Speed of the first start; memory and battery when a program is idle

## Order
1. Machines, tools, installers downloaded and checked (done 2026-12-24)
2. Round A at the same time: 1, 2, 3, 4. Then 5 and 6, which need what 4 changes in Wine's package
3. Merge, rebuild `wine-ment2k-look` once, new image
4. Round B: everything in every table again on the new image, plus a second set of real programs (the user picks or approves them)
5. Start tests, installation, update 9 on older machines, release

## Rules
- Real programs run only in throw-away machines, are not changed, and are never shipped. Read a program's terms before anything beyond using it.
- No crack, no serial numbers, no accounts, no program that needs a purchase. No downloads by agents: ask the main session with name, source and size.
- Raise no rights silently: an installer that wants administrator rights gets our password question or none, never a silent yes.
- Wine's security updates must still reach the user: every change to Wine stays in the one patch set, with the rebuild recipe kept working.

## Log
- 2026-12-24: release 8 published. New programs missing from the Start menu until the next logon: fixed. `real` done and merged: five programs from
  download to removal, right-click entries of programs, bold titles at 2x, Repair for .msi. `engine` started.
- 2026-12-24, evening: `installers` finished: 41 cases, 19 fixed, 14 worked already, 8 open (its TABLE.tsv). Not merged yet: its patch 01 goes in after
  `desktop`'s patches (tried together on a copy), its Wine part goes through `traces`. Test first after merging: Yes in the restart question.
  Owner decides: Visual Basic 6 and MFC 4.2 runtimes (Microsoft files; Windows 2000 had them, Wine has not); Inno Setup and InstallShield test downloads.
- 2026-12-24, 21:15: `engine` finished (crash box for 32-bit programs, full screen at 2x, Windows 3.1 programs, DOSBox for DOS programs, Compatibility page,
  993 -> 60 wake-ups a second). Not merged. Order tried on a copy, no rejects: `desktop` 01-11, `installers` 01, `traces` 01-05 (06 drops out: `desktop` 01 has
  the same fix), `engine` ment2k-wine, wine-wait, shortcut-target, games-dosbox, drwtsn32, then its apply-look patch on `traces`' apply-look with a higher LOOK_VERSION.
  Its launcher patch and the Wine package must be in the same release. Still open: MPEG-1 video (one 92 KB file from gstreamer1.0-plugins-bad, which then gets no
  security updates by itself: decide), DOSBox shows its own name in the title bar, a shortcut without a picture (`old one` in its shots).
- 2026-12-24, 21:30: `desktop` finished (26 fixed, 8 worked, 12 open or untested) and **merged with `installers` and `engine`** (launcher parts, `traces` 03 too).
  `desktop`'s icons went to `apps2/rootfs`. State before: `before-merge3` in the scratchpad. Waiting for `traces`: Wine package with everybody's Wine patches,
  `apply-look` (engine's patch, LOOK_VERSION above 6), its patches 01, 02, 04, 05 (they fit). No image may be built before: launcher and package belong together.
  Then: test all of it together in one machine, `look/`, image final26, full tests.
- 2026-12-24, 22:15: `traces` finished and merged: package `+ment2k2` (155 Wine files, all agents' patches), `apply-look` LOOK_VERSION 7, `net-look` and
  `run-ours`, update patch 02. Its joint test passed at 1x and 2x. Build final26 (release 9) started from snap36. Building machine `traces-build` and
  `/var/tmp/ment2k-winapps/{traces-src,traces-in,serve/traces}` stay until release 9 is out. Left for a later round: `look/` and the open lists in each REPORT.md.
- 2026-12-25, 00:05: final26 passed everything (start tests 29 + 29, installation, update 9 on releases 1, 7 and 8, the five real programs at 1x, two of them at 2x,
  the restart question). final27 (356cb77b) = the same plus the fix for the gap above "Windows 2000 Setup" on the try-out desktop; it is the image that goes out.
  The stretched Start button in the pictures of the release 1 machine is no fault: `update/tests/vm/traces.sh` sets the panel size to 56 by hand.
- 2026-12-25, for release 10 (tried in a copy of the installed release 9; not in an image yet):
  - .NET menu bars, toolbars and status bars: grey that fades to nearly white as in Microsoft's own colour table (was white), letters 8 points (were 11), the
    selected line of a menu is coloured (was white). All in `winelook/.../net-look`, same file size; the build log must not show `!! net-look`.
  - A program whose library is missing did nothing when started from the Start menu or by another program; only a double-click on the .exe gave a box.
    Now `wine-watch.py` reads Wine's own message in the log and `ment2k-wine nodll` shows "Unable To Locate DLL", whoever started it. This is the case of every
    installed Visual Basic 6 program as long as `msvbvm60.dll` is not there.
  - A .NET program that ends by an error at the start: "Program Error" box, and the error is written to drwtsn32.log.
  - Tests: `tests/case.sh` (six ways to start), `tests/real5.sh` (five real programs: installed, started, no false box). The IrfanView file is the German edition.
  - Two Setups at once: left as it is on purpose. Windows refuses the second one, but a hidden Setup that hangs would then block every later one.
  - Open: scripts asking `WshShell.SpecialFolders("Programs")` or `("StartMenu")` get an error (Wine does not know these names); entry point not found stays silent.
  - Checked at 2400x1600 as well. There the crash box named a program that was only open beside the crashed one: now it names the one that is gone (`who()`); seven of seven right.
  - MPEG-1 video plays: `libgstmpegpsdemux.so` and `libgstvideoparsersbad.so` out of gstreamer1.0-plugins-bad (chroot-setup.sh). With the first alone, as proposed in
    `engine/REPORT.md`, the picture is full of wrong blocks. The two files belong to no package: Ubuntu's security updates do not reach them, take them fresh with each release.
  - .NET texts showed "\\n" in 64 places, also in the file questions of Open and Save: real line ends now.
  - .vbs and .js stay with Notepad: Wine's script host shows message boxes, files, drives and the registry well, but `InputBox` does not exist, a script with an error ends
    without a word, `Popup` was not seen, `SpecialFolders("Programs")` fails. To do first: patch vbscript.dll, wscript.exe, wshom.ocx (`tests/vbs/`).
- 2026-12-25 02:45: all of this is in final28 (release 10, 77b85204): contents check, start 29 of 29 at 1x and 2x, full installation, fixes seen on the installed machine, 25 repeated
  starts, update 10 from releases 9 and 1 on and off. NOT published: the user's okay covered release 9 only.
- 2026-12-25, for release 11: **Windows Script Host works; .vbs and .js run by double-click.** The entry above about Notepad no longer holds.
  - Wine package `+ment2k3`: vbscript, jscript, wscript, cscript, wshom.ocx, scrrun patched: `InputBox`, error boxes with the original's texts, line and character, `SpecialFolders`,
    `Popup`, `//H`, `//S`, console windows. Tests in `tests/vbs/`: `lang.vbs` 69, `shell.vbs` 57, `js.js` 13, no fault; `err/` = 41 scripts with a deliberate error.
    `.vbe`, `.jse`, `.wsf`, `.hta` are not supported and stay with Notepad. `WScript.Version` says 5.8 on purpose (what Wine's engines are), the banner 5.1.
  - `ment2k-wine script HOST FILE` starts a script, from Explorer, Run, cmd and a .bat file. Right-click: Open, Open with Command Prompt, Edit, Print (WSH.INF).
  - Message boxes of Windows programs follow user32's own rule (`msgbox.c`): sizes from the font, broken at 5/8, then 6/8 of the screen, never narrower than the title.
  - A batch file waits for windowed programs, .msi files and scripts, and sees their exit code (`MENT2K_BATCH`), as cmd.exe does; at the prompt it does not wait.
  - Our own boxes: `libment2k-msgbox.so` keeps the title readable too (`title_room()`), the accessories' `message()` is a GtkMessageDialog now (its button stood at the right).
    Titles that do not fit end in "..." (`fidelity4/fix-caption-gradient.py` `ellipsis()`), before they faded out below the buttons.
  - Outlook Express: a program or script in a mail always asks first, "Always ask" cannot be switched off for it; attachments show the icon of their type (every one had the blank page).
  - Test machines: after swapping Wine's user32 end the user's wineserver, or every program hangs.
- 2026-12-25 11:00: release 11 = final29 (fcbb8851), update 11 (2b17d472): contents, start 29 of 29 at 1x and 2x, installation with and without internet, script tests on the installed
  machine, 25 of 25 repeated starts, UTM-style start, update from releases 10 and 1 on and off. NOT published. A script run with `wine` directly leaves double icons for its shortcuts
  (Wine's own .desktop files); through `ment2k-wine`, as every user's way does, there is one.
- 2026-12-25 11:30, games on installed release 11: `install-games` from the Command Prompt, 28 games + DOSBox + Pinball in about 6 minutes, no failure, 7 GB; all in their genre folders with
  their icons; all 30 opened (26 ask for the owner's files, Red Alert offers its freeware data, Half-Life and Counter-Strike ask about Steam, DOSBox runs). Found there and fixed **after
  final29** (goes into the next image): the Steam question said "Unspecified error" where it names a folder (`ment2k_words.plain(asks=True)` for questions and notices), and boxes made by
  `popdlg.message`, the update notifier and `netdrive.py` had their buttons in reverse order. Rule: with a GtkMessageDialog add the buttons last one first, `libment2k-msgbox.so` turns them round.
- 2026-12-25 07:50, final30 = release 12: both message box corrections are in the image. Contents 15/15, start 29/29 at 1x and 2x, installed with (571 s) and without internet (240 s), 25 of 25 repeated starts, UTM-style start, update 12 from releases 11 and 1 and off again. Not published.
- **Release 13 (2026-12-25):** the six Visual Basic 5/6 and MFC 4.0/4.2 libraries from the owner's CD are in the image ("Add them"). A test program in Visual Basic 6 runs as a new user's first Windows program;
  a program's own newer copies are not overwritten. Not tried: a large real Visual Basic program with its own `.ocx` controls.
