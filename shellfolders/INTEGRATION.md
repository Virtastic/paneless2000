# shellfolders/: Printers, Network, Fonts, Scheduled Tasks, Recycle Bin and drives in Explorer

## Round 2 (2026-12-22): the modern tools behind these folders are replaced
Round 1 (patches 01-06, now in `patches/merged-01-06/`) is merged. Round 2 is patches 10, 11, 12, 15, 16 plus the changed `rootfs/`.
There is no 13 or 14.

### Merge
1. `patch -p1` from the project root: `patches/10`, `11`, `12`, `15`, `16`. Each also applies alone. Checked at 11:45 on the tree that
   holds the 11:26 merge; run `tools/drycheck.sh` once more if the tree has changed since.
2. Copy `shellfolders/rootfs/` over `/` again, at the same place as before. Mode 755: `/usr/local/bin/paneless-add-printer`,
   `/usr/lib/paneless/schedtasks.py`. Refresh the hicolor icon cache.
3. **Merge 11 before the next build.** The build copies `shellfolders/rootfs` as it stands, and that folder already holds round 2. Without
   patch 11 Add Printer, printer Properties and Make New Connection would start nothing.
4. No new package is needed. No polkit rule, sudoers entry or group membership is added.

### New files (all under `rootfs/`)
| File | What it is |
|---|---|
| `usr/lib/paneless/cpl2/wizard97.py` | The Win2K wizard frame (504x386 pages, welcome and header art) that both wizards share |
| `usr/lib/paneless/cpl2/addprinter.py` | Add Printer Wizard, and the Add Standard TCP/IP Printer Port Wizard inside it |
| `usr/lib/paneless/cpl2/printerprops.py` | Printer Properties, Printing Preferences, Advanced Options |
| `usr/lib/paneless/cpl2/printadmin.py` | The CUPS commands (lpinfo, lpadmin, lpoptions, cupsenable, lp) |
| `usr/lib/paneless/cpl2/netconwiz.py` | Network Connection Wizard |
| `usr/lib/paneless/cpl2/dialer.py` | Connect, Connecting, error window with Redial, wrong password, Connection Complete: templates of rasdlg.dll, errors of mprmsg.dll |
| `usr/lib/paneless/cpl2/netconns.py` | NetworkManager over D-Bus, with the secret agent for the typed password |
| `usr/local/bin/paneless-add-printer` | What the Print dialog's Add Printer icon looks for |
| `hicolor/*/apps/paneless-conn-dial*.png` | Connection icons (16 and 32 px, 1x and 2x), our own drawings |

Changed in `rootfs/`: `cpl2/cupsinfo.py`, `cpl2/fontinfo.py`, `paneless-explorer/shellfolders.py`, `Shell Folders/Fonts/.paneless-folder.json`.

### Patches
- **10 explorer**: white Address list with icons and tree indents; a font file can be dropped on the Fonts folder.
- **11 cpl2**: `paneless-cpl2 addprinter | printerprops QUEUE [TAB] | printerprefs QUEUE | netwizard | netconnect UUID`, with a table of
  the modern program to start when one of them cannot load.
- **12 network**: Make New Connection and `paneless-connect-wizard` (when there is no Wi-Fi card) open the wizard.
- **15 everyday**: the help page's link opens the Network folder, not nm-connection-editor.
- **16 filedlg**: Page Setup > Printer > Properties opens Printing Preferences of that printer.

### How rights and passwords are handled
- CUPS: the command runs as the user first. If CUPS answers "Forbidden", the same command runs once through `pkexec`, so pkginstall's
  password prompt asks. Cancelling gives "Access is denied." and the window stays open. A printer address that holds a password is refused.
- NetworkManager asks polkit itself. A VPN or broadband password that is not saved is handed over once by our secret agent, only to
  NetworkManager and only for that connection. With "Save password" NetworkManager keeps it in its own root-only file.
- A test looked for the password in the process list, the logs and the home folder: nothing found.

### Greyed because nothing real is behind it
Dial-up to private network, Accept incoming connections; VPN types without an installed plugin; Additional Drivers, bidirectional support,
printer pooling, availability hours, spool options, Print Processor; Duplex for a printer that has no duplexer; the printer's name
(CUPS cannot rename a queue).

### Tested in the harness only, with stand-ins (`tools/fakecups`, `tools/fakenm`)
All 33 windows at scale 1 and 2 (`tools/shots2.sh`, pictures in `shots/after2/`), next to real Windows 2000 in `compare/compare-*-1x.png`
and `-2x.png` (`tools/compare2.sh`).
- Printers: local and network printer, TCP/IP port, new USB printer found, Have Disk with a PPD, default, test page; refused and accepted
  authorisation; Properties and Preferences saved and read back; entry points in the folder, the Print dialog and Page Setup.
- Network: PPTP, OpenVPN import, PPPoE and direct cable profiles, each accepted by libnm's own check; wrong password, right password,
  saved password, unreachable server, refused creation; connect, disconnect, rename, delete, desktop shortcut.
- Fallbacks: with a broken module each of the five commands started the modern tool; without NetworkManager too.
- After the 11:26 merge everything was photographed again on that tree (with `shell3/rootfs`), and the five fallbacks were repeated.
  Keyboard, System's dialogs, Add Fonts and the task wizard still start through the changed `paneless-cpl2`. Mouse does not start in this
  harness ("constructor returned NULL" in `w2kdlg.py`), and it fails the same way without patch 11: check it in the VM.
- Windows opened from the Printers folder by a real double-click get the focus.
- Fonts: a good file is copied to `~/.local/share/fonts` and its icon appears at once; a second drop and a broken file give a message.

### Not tested
A real printer, the real CUPS and NetworkManager services, the real password prompt together with these windows, a real VPN or PPPoE
server, a VM and the Pixelbook.

### Known gaps of round 2
- Still modern: Properties of a VPN, broadband or direct connection (nm-connection-editor), the print queue window, Server Properties,
  and Find Printer in the Print dialog (system-config-printer).
- No Security tab in Printer Properties, so the tabs sit in one row; real Win2K has two.
- No real screenshot was found for: Advanced and Device Settings tabs, Printing Preferences, Locate and Browse for Printer, the Add Printer
  finish page, Connection Availability, the Connect dialog, the Address list. Those follow the general Win2K layout and are unconfirmed
  (`compare-no-reference-*.png`).
- An OpenVPN file whose private key has its own password: our dialog does not ask for that one.
- PPTP is an old, weak protocol. The profile asks for MS-CHAP v2 with MPPE encryption, the best it can do.
- The harness has no Verdana, so wizard headings there use another bold font. Measured against `iefonts/`' Verdana Bold, the real
  heading has the same letters and nearly the same width.
- Permanent delete still shows a modern red X. Win2K's picture is shell32.dll icon 161 (142-144 are the Recycle Bin questions). `icons/sources/`
  keeps only the 111 icons the theme uses and these are not among them, so nothing is included. The full archive is named, with its
  checksum, in `icons/SOURCES.md`; `fileops.py` uses the icon name `edit-delete` in the places to change.

---
# Round 1 (merged 10:31)

## Merge
Checked against the tree of 2026-12-22 10:25, which already holds QA round 4 patches 00-12 and reviewfix 10/15.

1. Apply `patches/01`-`06` with `patch -p1` from the project root, in order (each also applies alone). There is no 07 or 08: the
   menu colour fix that was in 08 is in the tree already (fidelity4, QA 11).
2. Copy `shellfolders/rootfs/` over `/` AFTER explorer, cpl2, network, apps, startmenu and everyday. Keep mode 755 on
   `/usr/lib/paneless/schedtasks.py` (task units run it).
3. New icons in hicolor: refresh the icon cache as for the other folders.
4. Patch and rootfs belong together: 01 without the rootfs shows no new folders, and every command keeps its old window.

`tools/drycheck.sh [--ours-first] PATCH...` repeats the dry-run in a new directory. State at 10:25:
- Already in the tree (reverse dry-run clean), and ours apply on top: inetcpl 02, keys 02/03, perf 10, wine 05.
- Still waiting, clean before or after ours: futureapps 01, perf 03, shell3 01/04/06/08/09/11, winupdate 01/02.
- Not ours, but they fail on each other: futureapps 01 then shell3 01 (paneless-startmenu); shell3 08 then winupdate 01 (paneless-cpl2).

## How it works
- `/usr/share/paneless/Shell Folders/<name>/.paneless-folder.json` registers a folder: `shell:printers`, `shell:ncpa`, `shell:fonts`,
  `shell:tasks`, its web-view text, aliases, class id and `fallback_exec`. `paneless-explorer/shellfolders.py` holds the providers.
- If a provider cannot load, Explorer starts `fallback_exec` (the old window, `--window`).
- `paneless-cpl2 printers|fonts`, `paneless-ncpa`, `paneless-cpl schedtasks` hand over to Explorer; `--window` gives the old window.
- Recycle Bin: `/usr/lib/paneless/recyclebin.py`, an inotify watch inside the running `paneless-tray`. No new resident process, no polling.
  It rewrites `Icon=` in the user's `Recycle Bin.desktop` and sets the xfdesktop checksum. Explorer windows listen themselves.
- Scheduled Tasks: `/usr/lib/paneless/schedtasks.py` keeps tasks as systemd user timers `paneless-task-*` in `~/.config/systemd/user`.
  View > Show System Tasks lists systemd's own timers, read-only.
- Add/Remove Hardware: `paneless-cpl hdwwiz` (`cpl2/hdwwiz.py`); Finish opens Device Manager.

## Also in patch 01 (small Explorer fixes)
- Read-only files are asked about with Win2K's wording; several files get Yes / Yes to All / No / Cancel.
- Esc or the Close button in a box that has Cancel now means Cancel. It meant No, so the delete and Confirm File Replace prompts
  went on with the next file.
- Empty files get the icon and type of their extension.
- Explorer's Desktop view no longer lists My Computer, My Documents, My Network Places and Recycle Bin twice.

## Tested in the harness only (Xvfb, Ubuntu 26.04 userland, marco, PANELESS theme)
CUPS, systemctl, NetworkManager and drives were stand-ins (`tools/fakecups`, network/'s own mock, `tools/fakedrives`).
- Scale 1 and scale 2: every folder, both wizards' first pages, a task's Schedule page, font viewer (`shots/after`, `shots/after-2x`).
- 25 entry-point runs opened the right window (commands, aliases, class id, `C:\WINNT\Fonts`, Run: "control printers", ncpa.cpl, ...).
- Forced failures: provider file broken, and each library missing: the old window opened, Explorer kept running.
- Printers: default tick follows `lpoptions`, refused delete says "Access is denied.", deleted default, Create Shortcut, menus.
- Network: Disable, Enable by double-click, Folders tree, Address list, web-view text.
- Fonts: 49 Win2K fonts, multi-selection, viewer. Control Panel to a folder and Back/Up.
- Tasks: wizard pages, create, run, failed start, delete, change the schedule with Apply, system tasks read-only. 16 date rules checked;
  units pass `systemd-analyze verify`.
- Recycle Bin: file deleted and bin emptied outside Explorer: desktop icon, tree, title and Address switch.
- Drives: floppy, empty CD, USB stick, card reader; "Insert disk", "is not accessible", "Cannot Eject Volume".
- The delete prompts and ten entry points also ran on two merged copies: with the waiting shell3 patches and perf 03, and on the 10:25 tree
  plus only our patches.
- The task sheet's Task and Settings pages were changed last and seen at scale 1 only.

Testing Network: Explorer is already running after login (D-Bus) and keeps its own environment. Without NetworkManager and without
`PANELESS_NET_MOCK=1` in THAT process, the old window opens; that is the fallback working. End `explorer.py` in the harness first.

## Not tested
Real CUPS, NetworkManager, udisks/GVfs drives and a running systemd user session; the wizard's eject page with a real drive; clicking the
web-view links; a task firing at its time. No VM or hardware run.

## Known gaps
- Printers cannot be renamed (CUPS queue names are fixed).
- No real Win2K screenshot of the Fonts folder was found, so its web-view pane is unconfirmed.
- Wizard pictures and task icons are our own drawings; a task does not show its program's icon.
- Task sheet: no Security tab, no "?" button; idle, wake and "stop on battery" options are grey. No password page.
- Tasks run only while the user is logged on; "When my computer starts" means at logon.
- The hardware wizard's Uninstall leads to Device Manager and removes nothing.
