# shell3/: Taskbar, Search, Folder Options, cmd, Mouse/Keyboard, Help contents, Run names

## Merge
1. Copy `rootfs/` over `/` (after startmenu/, shell2/, cpl2/, everyday/, admintools/, cmd/; before perf/ and updatesafe/).
   All files are new. Executable: `usr/local/lib/paneless/startmenu-connections`,
   `usr/local/lib/paneless/admintools/console.py`.
2. From the project folder: `for p in shell3/patches/*.patch; do patch -p1 < $p; done`. Each is dry-run clean alone and in sequence.
   01 and 06 need `rootfs/` (programs.txt, help.txt). **05 needs 10** (search.py draws its title with the helper that 10 adds to Explorer's w2kdraw.py).

| Patch | Content |
|---|---|
| 01 | Start menu: Personalized Menus, Scroll Programs, real lists under Printers and Network, 16 px icons; Start > Run uses programs.txt |
| 02 | Log Off Windows: Yes/No, original layout |
| 03 | Group box line and caption position; lists and text areas pure white (were #fcfcfc everywhere) |
| 04 | Folder Options 386x468, 3-D check boxes in Advanced settings |
| 05 | Search pane: Help button, Indexing Service link, bold title |
| 06 | cmd: `cd` without `/d`, TEMP, `..\x`, `/?` help, `cmd /c` follows the rules of a typed line, program names |
| 07 | cmd: block selection (Mark) |
| 08 | Mouse and Keyboard on the original main.cpl layouts, jack-in-the-box, original mouse picture |
| 09 | Control Panel opens no stock Xfce window |
| 10 | Explorer's web view title in the real weight |
| 11 | Explorer: Control Panel hides its two hidden files |
| 12 | Help: 16 books, Start Here page, window size 550x450 |

An earlier patch 10 (tray) was dropped: tray/ contains it.

**winupdate/ 01 touches the same file as 08** (`cpl2/.../bin/paneless-cpl2`). 08 changes: the usage text (the `mouse` line, new `keyboard` and
`sysdlg` lines), one CSS line `.paneless-cpl2-sized { padding-bottom: 2px; }`, and two applets `'keyboard'` and `'sysdlg'`. It is based on the tree
that already has winupdate/.

## Program names: one table for Start > Run and cmd
`/usr/share/paneless/startmenu/programs.txt`: `name <TAB> program and arguments [<TAB> file that must exist]`.
- Replaces WIN_ALIASES, WIN_COMMANDS, CONTROL_ARGS and CONTROL_FOLDERS in paneless-startmenu and the name list in cmdrc.
- To add a program, add a line. Several lines for one name: the first one that is there wins.
- appsnew/: sndvol32, cdplayer, narrator and hypertrm in `/usr/local/bin` are used as soon as they exist. Other names need a line.
- The coordinator asked for `resolve(key)`. I used the table instead, so Run and cmd cannot differ; `tools/check-table.py` compares it with PREFER.
- Nothing behind the name = "Cannot find the file" box: mobsync, dialer, secpol.msc, gpedit.msc, mmc, pinball until the game is installed.
- `cmd /c calc` and `start` could lose the program when cmd closed right after starting it; fixed (`trap '' HUP`).

## Tested (Xvfb harness only; no VM, no hardware)
- Run names: `tests/run-names.tsv` (window class and command line of what really started). cmd names: `tests/cmd-names.tsv` (what cmd would start,
  with a stand-in for `setsid`; a few were also started for real). Arguments: `tests/cmd-program-arguments.out`.
- Run box itself: typed `calc` (our Calculator) and `mobsync` (error box).
- cmd: `tests/cmd-*.in/.out`, repeated after the last change to cmdrc (`tools/cmdregress.sh OUTDIR`). Pictures: `compare/`.
- `ping`, `ipconfig`, `chkdsk`, `tlist`, `tracert` from Run: the console closes when the command ends, as in Windows; in the harness (no network)
  that was too fast to see. `cmd /c pause` and `cmd /k ipconfig` show the window.
- The pictures were made before the new Tahoma letters of fonts/ (2026-12-22) reached the tree.

## Not tested
Real systemd, polkit, CUPS and NetworkManager; enabling a disabled connection; Personalized Menus ageing over days; triple click in cmd; touch.

## Known gaps
- Fonts: some real dialogs use Microsoft Sans Serif where we draw Tahoma (Mouse "Cancel", Keyboard "Character repeat", Display "Colors"); Date/Time uses Tahoma.
- System Properties is approximate (416x434). Mouse > Pointers: Save As, Delete, Use Default, Browse and shadow are greyed. Keyboard: Caps Lock choice greyed.
  Slider ticks 1-3 px off. Group box line 1 px lower than real on some sheets.
- cmd: no horizontal scroll bar. `notepad C:\a b.txt` without quotes opens two names (real Notepad takes the whole line).
- Search: Relevance column empty. Folder Options > Offline Files greyed. `%ALLUSERSPROFILE%` has no folder.
- `admintools/.../snap_misc.py:305` says the Indexing Service is not installed, which contradicts the Search dialog.
- "Use Personalized Menus" is on by default in Windows 2000 (KB 233101); startmenu.conf ships it off. Main session's decision.
- Help start page: the three photographs are left out. Taskbar Help icon differs from the real one.
- paneless-mspaint's window class is `org.xfce.ristretto` when it starts without a file (accessories/).

## Stock windows that can still open
Display > Settings > Advanced (xfce4-display-settings); Sounds > recording Volume/Advanced (pavucontrol); printer Properties and Add Printer
(system-config-printer); Explorer Format (gnome-disks); Map Network Drive and Synchronize (gigolo); Make New Connection and wireless wizard
(nm-connection-editor); HyperTerminal (gtkterm); Narrator (orca); On-Screen Keyboard (onboard); XF86Display key (xfce4-display-settings).
