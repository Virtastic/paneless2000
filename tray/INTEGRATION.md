# tray/: notification area, clock and taskbar menu

## Merge
From the top of the tree, in this order (each is independent, all pass `patch -p1 --dry-run`):

| Patch | Files | What |
|---|---|---|
| `01-theme-tray-geometry` | paneless-fixes.css, xfce4-panel.xml | box = 76 + 18 n px, first icon 4 px from the frame, clock position, icon order, Start button with Quick Launch off |
| `02-paneless-tray` | everyday `paneless-tray` | battery/AC and volume icons that survive late services; Windows tooltips and menus; loads popups' `traywatch` when present |
| `03-network-tray` | network `tray.py`, `app.py` | LAN/wireless/Bluetooth icons: Windows names, tooltips, menus, retries |
| `04-show-clock` | shell2 `taskbar.py` | **bug in the current tree:** "Show clock" off broke the taskbar at the next login |
| `05-icon-switches` | cpl2 `power.py`, `paneless-cpl2`, `paneless-cpl`, network `status.py` | the three "show icon on the taskbar" check boxes |
| `06-build` | build.sh, chroot-setup.sh | stages `tray/rootfs` and `tray/xfce4-panel/debs` |

`06` needs the folders `tray/rootfs` and `tray/xfce4-panel/debs` where they are. `02`, `03` and `05` need `tray/rootfs` (`trayconf.py`).

**Leave out, already contained in 02:** `perf/patches/03` (and `shell3/patches/10`, which shell3 has withdrawn meanwhile). (`shellfolders/patches/06` is merged; 02 is made against that.)
If the tree moves again: `tray/tools/rebase.sh` merges the change into this folder's copies and rebuilds the patches.
Tested in both orders with the other pending patches of shell3, winupdate, shellfolders and popups: no other conflicts.

## Panel packages
`tray/xfce4-panel/debs/` = version `4.20.7-1build1+paneless2`: hidpi2's patches 2001 and 2002 plus 2003 (tray cells), 2004 (taskbar
menu), 2005 (tooltips). It sorts below a security update `4.20.7-1ubuntu0.1`, as updatesafe asks, and replaces both hidpi2's
and updatesafe's panel debs. A security update would bring the stock panel back until ours is rebuilt.
Next rebuild: `tray/xfce4-panel/build-xfce4-panel.sh` (takes hidpi2's source and patches).

## New files (`tray/rootfs`)
- `/usr/local/bin/paneless-taskbar VERB`: the menu's commands (datetime, cascade, tileh, tilev, minimize, undo, taskmgr, properties, quicklaunch)
- `/usr/local/lib/paneless/tray/arrange.py`, `trayconf.py`
- `/usr/lib/paneless/cpl2/connprops.py` + `dlg/netshell/DIALOG_16004.txt`: `<Connection> Properties`
- `/usr/share/paneless/tray/speaker-16.png` replaces everyday's, so `tray/rootfs` must be copied after `everyday/rootfs`

All of them ran through `/usr/lib/paneless/pyrun`; nothing to add to perf's `KEEP`.

## Which icons show, and why
| Icon | Default | Switch |
|---|---|---|
| Volume | always | Sounds and Multimedia: "Show volume control on the taskbar" |
| Power | only with a battery: plug on AC, battery otherwise | Power Options, Advanced: "Always show icon on the taskbar" (off = only on batteries, as in Windows) |
| Each network connection | on. Windows had this **off** for a LAN; it is on because the owner expects a network icon | connection Properties: "Show icon in taskbar when connected" |
| Bluetooth | only once a device is paired | - |
| Unplug or Eject Hardware | only with a removable drive (needs popups/) | its own dialog |
| Updates | only when updates wait (pkginstall/) | - |

Settings are in `~/.config/paneless/tray.conf` (`volume`, `power`, `net.<adapter>` = 0/1).

## Check in the VM
1. Log in: volume and network icons are there. On the Pixelbook also power.
2. `xfce4-panel -r`: the same icons return in the same order.
3. Taskbar Properties, "Show clock" off, OK, log out and in: taskbar is there without a clock. On again.
4. Right-click the clock: "Adjust Date/Time" is first after Toolbars. Double-click: Date/Time Properties.

## Tests
`tray/tools/`: `sync.sh b` (test root from the current tree + this folder), `final.sh 1|2` (regression at 1x or 2x), `switches.sh KEY`,
`verify.sh` (patches give the tested files), `mkpatches.sh` (rebuild and dry-run), `combo.sh PATCH...` (conflicts with others).
