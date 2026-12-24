# dialogs: how to merge

From the project root, in number order (checked in sequence against the untouched tree of release 6):

    for p in qa/round11/dialogs/patches/*.patch; do patch -p1 < "$p"; done

then copy what a patch cannot carry: every line of `patches/BINARIES.txt` from `qa/round11/dialogs/rootfs/PATH` to `PATH` (same mode), and the one link in its last line
(`cp -a`, not `cp`). `tools/mkpatches.sh` makes all of it again and proves that patches + copies = `rootfs/`.

No new package, no sudoers line, no group. Two new polkit actions, both `auth_admin` (password every time) for all three cases.

| Patch | Modules | What |
|---|---|---|
| 01-dialog-kit | cpl2 `w2kdlg.py`, apps `ment2k-cpl`, theme-fixes, combos | rows, group boxes, focus dots, tracks, greyed underlines; a list opens by a click anywhere on its field; Network Identification page |
| 02-letters-and-wizards | appsnew, shellfolders, shellnet, sweep, admintools, cpl2 | two bold fonts made from the CD's outlines, the Wizard 97 windows |
| 03-regional-power-date | cpl2 | Regional Options, UPS, Date/Time |
| 04-display | cpl2 | Appearance, Effects |
| 05-network-properties | tray, shellfolders | LAN and TCP/IP Properties |
| 06-common-dialogs | filedlg, accessories2, appsreal, apps | Open, Font, Color, Notepad's Font |
| 07-welcome | everyday | Getting Started |
| 08-display-advanced | cplreal | Troubleshooting and Color Management; the question after a change counts down |
| 09-sound | cplreal | Sounds > Hardware > Properties |
| 10-new-monitor | popups | a monitor seen for the first time gets the wallpaper of the others; `newmonitor.py`: the question "Another monitor is now connected..." really comes (Xfce turns the monitor on itself a moment before, so our check "still dark" ended silently and the desktop shrank to the size of the new monitor), only once, and it goes away when the monitor is pulled out |
| 11-network-identification | cplreal, shell3 | computer name and primary DNS suffix |

01 has the page of 11 in `ment2k-cpl`: take both or neither.

## New files
| Module | File (below `MODULE/rootfs/`) |
|---|---|
| appsnew | `usr/share/fonts/truetype/ment2k/MENT2K-MSShellDlg8-Bold.ttf`, `MENT2K-Verdana16-Bold.ttf` (names filtered out of font lists by "MENT2K"); outside rootfs: `appsnew/tools/make-shelldlg-bold.py`, `make-verdana16.py` |
| cpl2 | `usr/lib/ment2k/cpl2/checklist.py`; `usr/share/ment2k/cpl2/dlg/powercfg/DIALOG_113.txt`; link `usr/share/xfce4/backdrops/xubuntu-wallpaper.png` -> `../../ment2k/Background.png` (what xfdesktop shows on a monitor without settings; the package's own link is replaced, `updatesafe` diverts it) |
| cplreal | `usr/lib/ment2k/cpl2/`: `accel.py`, `colourprof.py`, `netid.py`, `sounddev.py` |
| cplreal | `usr/local/libexec/ment2k-accel-helper`, `ment2k-netid-helper` (**755**, root part, fixed words or checked JSON only) |
| cplreal | `usr/share/polkit-1/actions/org.ment2k.acceleration.policy`, `org.ment2k.identification.policy` |
| cplreal | `etc/X11/Xsession.d/42ment2k-accel` (644, sourced) |
| cplreal | `usr/share/ment2k/cpl2/dlg/`: `deskperf/` and `icmui/` (template, strings), `netid/DIALOG_104.txt`, `DIALOG_112.txt`, `strings.txt` (103 stays in shellnet), `mmsys/DIALOG_1009.txt`, `DIALOG_4868.txt` |
| cplreal | `usr/share/ment2k/cpl2/ico/`: `deskperf-100-32`, `icmui-100-32`, `icmui-101-32` (each `.png` and `@2.png`) |
| popups | `usr/local/lib/ment2k/popups/monitorpaper.py` (not to be confused with `newmonitor.py`, which exists already and is patched) |
| shellfolders | `usr/share/ment2k/cpl2/img/`: `wizard-network.png`, `wizard-network-head.png`, `wizard-printer.png`, `wizard-printer-head.png` |
| tray | `usr/share/ment2k/cpl2/ico/netcomp-{adapter,client,protocol,service}-16.png` |

Rebuilt from the changed source: `libment2k-msgbox.so` (theme-fixes), `libment2k-filedlg.so` (filedlg).

## Check after the build
- `fc-list | grep -c 'MSShellDlg8\|Verdana16'` = 2.
- `theme-fixes/.../recolor-assets.py` has a table of its own for the pictures of the scroll boxes (one wrong grey in every GTK 3 scroll bar): it runs in the build, nothing to do.
- `stat -c %a /usr/local/libexec/ment2k-{accel,netid}-helper` = 755; `readlink /usr/share/xfce4/backdrops/xubuntu-wallpaper.png` = our picture.
- Display > Settings > Advanced shows five pages; System > Network Identification > Properties > More opens.
- On the Pixelbook (i915): Troubleshooting one step down, restart, screen comes up, back to Full. A VM cannot prove i915. If the screen stays dark: text console, delete
  `/etc/X11/xorg.conf.d/30-ment2k-accel.conf`.
- Files the helpers write on an installed machine are not ours to update: `/etc/ment2k/acceleration`, the file above, `/etc/hostname`, `/etc/hosts`,
  `/etc/systemd/resolved.conf.d/50-primary-suffix.conf`.
