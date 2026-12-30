# winupdate: Windows Update and Automatic Updates

Replaces everyday/'s first `paneless-windowsupdate`. The page and the Internet Explorer frame are drawn in GTK3: no web engine, so no
web page or browser add-on can start an installation.

## Merge
1. `patch -p1` from the project root, any order: `01-cpl2-launcher`, `02-control-panel-entry`, `03-build-stage`, `04-chroot-setup`.
   01 also applies after shell3/'s 08 (tested both ways). Stale again? `python3 winupdate/tools/mkpatches.py` makes them anew.
   Former 05 (polkit agent registers again after a polkit restart) is already merged.
2. The block of 04 must stay after everyday/, cpl2/, pkginstall/ and tray/, and before futureapps, perf and updatesafe.
3. `chmod 755` in the block matters: `helper` runs through pkexec, `aptinfo` and `sources` are started directly.

| File | What it is |
|---|---|
| `/usr/local/bin/paneless-windowsupdate [--updates]` | start; `--updates` scans at once (used by pkginstall/'s notifier) |
| `/usr/lib/paneless/winupdate/` | `app.py` pages, `page.py` layout, `ieframe.py` frame, `dialogs.py`, `backend.py` PackageKit and jobs, `group.py` packages to entries |
| `.../aptinfo`, `.../sources` | read-only apt view; snaps, Flatpaks, firmware, Outlook Express, history. Both run as the user |
| `.../helper` | the only part that runs as root; takes fixed words, never package names, files or addresses |
| `/usr/lib/paneless/cpl2/wuaucpl.py` | Automatic Updates (Control Panel), from the original dialog template |

## Passwords
- `org.paneless.winupdate.{outlook,repair,auto}` are `auth_admin`: ask every time, like pkginstall/. The prompt is pkginstall/'s Run As box.
- apt updates ask nothing: Ubuntu's own polkit rule lets a logged-on administrator install updates of installed packages.
- Snaps ask once for all of them, with snapd's own sentence; its policy is not ours to change.

## Automatic Updates
| Choice | apt (`21paneless-automatic-updates`) | Outlook Express timer | snaps |
|---|---|---|---|
| Notify | lists only | off | held |
| Download and notify | lists + download | off | held |
| Install on a schedule | all on, `apt-daily-upgrade.timer.d/paneless-schedule.conf` | on | not held |
| Turned off | all off | off | held |
| As delivered | no file of ours: Ubuntu's defaults | on | not held |

**With updatesafe/:** no shared files. Ours is `21paneless-automatic-updates` (numbers only) plus the timer drop-in; updatesafe has `52`
(Mozilla as an allowed source), `90` (keep config files) and `99`. `20auto-upgrades` and `50unattended-upgrades` stay Ubuntu's.
Checked in the VM with updatesafe's files and Ubuntu's real daily script (`tests/vm/offcheck`): "off" refreshes nothing and installs nothing,
the Outlook Express timer is disabled and snaps are held. Back to install: all three run again, with Mozilla's source allowed.
`99paneless-reapply` was left out of that check (its program was not in the VM).

## Tested for real (26.04.1 live session in a VM, Ubuntu's archive, 1x)
- Scan of 434 packages. Installed: 6 entries; 25 critical updates with a new kernel; the last 10 entries (138 MB).
- Snaps: two runs, all five waiting snaps, including snapd restarting itself; then two of them again to check the download bar.
- Restart question, OK: the machine restarts. Read more (changelog). History from the real logs. Personalize.
- Cancel while downloading (apt, snap): nothing changed. Network cut while downloading. No network at the start.
- apt lock held by another program: named, Retry works. Window killed while dpkg ran: installation finished, no half-installed package.
- Unfinished package: repair offered, done after the password. Password refused: nothing changed.
- Automatic Updates: notify, Tuesday 3:00 (systemd shows that time), off, default; password box, Cancel.

## Tested only in the harness (stand-in PackageKit, `tests/mock/run`)
- Phased and held-back packages, updates that remove programs (list shown first), repair that must remove, licence page, low disk space,
  failed configuration, failed download, partly installed, snapd not answering. Flatpak, firmware and Outlook Express entries.
- Scale 2 on a 2400x1600 screen: Pick, Review, download window, Complete with restart question, History, Personalize, and the applet.

## Not tested
- Flatpak, firmware and `/opt/thunderbird` updates with real data. Firmware is never selected by itself.
- A click on the notifier's balloon (the command it runs was tested). An installed system: every real run was in the live session.
- The patched build itself: patches and shell syntax were checked, no ISO was built.

## Known gaps
- No real capture found of the Automatic Updates dialog, the history page, the error pages or the download window's exact layout;
  the applet follows the original template, the others the style of the captured pages.
- Real pages next to ours: `compare-*.png`. Text within about 1 px. Differences: page headings use a look-alike font, the
  frame is IE 5 (3 px higher, two status panes) where some captures show IE 6, the question icon is Windows 2000's, not XP's.
- "Declined Updates" is greyed: declining single updates is not built.
- Snaps: the install bar can stand still for a minute while snapd checks a large file.
- In the live session `dpkg --audit` lists packages without file lists. That comes from the stock live layer, not from updates.
