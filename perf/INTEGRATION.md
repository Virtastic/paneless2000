# perf: start-up time and background programs

All numbers come from the Xvfb harness on the build host (real 26.04 programs, no systemd, no NetworkManager, UPower or sound
server). Start-up runs are pinned to 4 efficiency cores, before and after alternating. Nothing was measured on a Pixelbook.

## Merge
1. From the project root: `for p in perf/patches/*.diff; do patch -p1 --dry-run < $p && patch -p1 < $p; done`
2. `build.sh` then stages `perf/rootfs`; `chroot-setup.sh` copies it and runs `finalize.py`.

**Order in `chroot-setup.sh`:** the `perf` block goes after every step that adds or edits our files, and before the
`updatesafe` block (`paneless-reapply --build` records checksums). Move it down if a later merge adds a step below it.

| Patch | What |
|---|---|
| 01 | `build.sh`, `chroot-setup.sh`: stage `perf/`, run `finalize.py` last |
| 02 | network tray: 500 ms while there is traffic, 1 s after 3 s of silence, no timer while nothing is connected; bursts of NetworkManager signals give one refresh |
| 03 | volume/battery tray: no 60 s timer. The battery "changed" handler never fired before (its object was freed), so the icon was up to 60 s late; now it follows UPower. Sounds of programs no longer start 4 `pactl` each |
| 04 | screen saver lock daemon: told by xfconf when a setting changes, no `xfconf-query` every 30 s |
| 05 | balloons: started by D-Bus with the first notification, gone after 5 idle minutes; the autostart entry is deleted |
| 06 | `paneless-hidpi --apply`: reads all settings in 3 calls, writes only what differs |
| 07 | Getting Started and the shell2 setup leave before loading GTK/XML when there is nothing to do |
| 08 | "?" button helper: no `ldconfig` in every program |
| 09 | `keys/` Utility Manager: finds programs started through `pyrun`. **Needed with 01** |
| 10 | `paneless-cpl mouse/display`: hands over to `paneless-cpl2` before loading GTK, not after |
| 11 | `qa/smoke/static_check.py`: knows what `finalize.py` changes. Without it the smoke test fails on the new bytecode files |

03 and `tray/`: `tray/` works on a copy of `paneless-tray` that already holds 03. Merge 02 first, then either 03 or `tray/`'s version.
Checked with the other folders' pending patches (`perf/tools/clash.sh`): all fit before and after these.
`shellfolders/04` is the exception in that tool only: it cannot copy file names with spaces. It fits when applied first.

## New files
- `/usr/local/lib/paneless/perf/finalize.py`: last build step, safe to repeat.
  1. Drops embedded sRGB profiles from our theme and icon PNGs (298 files with the 2x copies). gdk-pixbuf colour-converts such
     images: about 21 ms of CPU for one scroll bar arrow instead of 0.7 ms. Decoded pixels are identical.
  2. Changes `#!/usr/bin/python3` to `#!/usr/lib/paneless/pyrun` in 61 programs. Left alone: root helpers, greeter, lock screen,
     password prompt, installer, `pixelbook*`, `wine/`, `office*/`, `pkginstall/`, `winupdate/`, `updatesafe/` (list: `KEEP`).
  3. Writes bytecode for all our Python code. Users cannot write it in `/usr`, so it was compiled again at every start.
  4. Remakes the Win2K and Idk2k icon caches.
- `/usr/lib/paneless/pyrun`: python3 with cached bytecode for the main script and without `asyncio`, which PyGObject loads in every
  program (about 45 % of a GTK start). A program that uses asyncio gets the real one.

Undo: `PANELESS_PYRUN_PLAIN=1` turns off the asyncio part for one program. To undo all of it, leave out the `finalize.py` line.
After a Python upgrade (3.14 to 3.15) programs still work but compile at each start until `finalize.py` is run again.

## Results
Time to first window and CPU of the whole process tree, medians of 9, ms:

| Program | Window before | after | CPU before | after |
|---|---|---|---|---|
| Mousepad | 465 | 438 | 470 | 290 |
| Explorer, My Computer | 516 | 338 | 640 | 340 |
| Explorer, My Documents | 560 | 354 | 680 | 370 |
| Run (cold) | 398 | 279 | 440 | 280 |
| Task Manager | 422 | 302 | 660 | 450 |
| System Properties | 472 | 290 | 550 | 270 |
| Mouse Properties | 702 | 408 | 750 | 330 |
| Display Properties | 668 | 544 | 750 | 510 |
| Date/Time | 359 | 264 | 360 | 230 |
| Calculator | 275 | 217 | 260 | 190 |
| Command Prompt | 317 | 253 | 470 | 320 |
| Notepad | 291 | 222 | 350 | 190 |
| Registry Editor | 341 | 194 | 440 | 180 |
| Search | 456 | 303 | 570 | 280 |
| zenity (GTK4, control: nothing changed) | 284 | 284 | 580 | 580 |

At 2x with the doubled bitmaps (9 runs): Explorer 499 to 347 ms, Task Manager 499 to 312, Mouse 935 to 532, Mousepad 398 to 362.

Background programs, 60 s idle (connected, no traffic). PSS includes swap:

| Program | MiB before | after | wakes/s before | after |
|---|---|---|---|---|
| paneless-nettray | 28.6 | 17.2 | 2.18 | 1.22 |
| paneless-tray | 27.9 | 16.2 | 0.20 | 0.23 |
| paneless-startmenu | 26.1 | 16.5 | 0.18 | 0.22 |
| paneless-balloon | 18.9 | not running | 0 | 0 |
| screensaver-lockd | 14.1 | 9.0 | 0.13 + a process every 30 s | 0 |
| all, with marco, panel, desktop, nm-applet | 200.2 | 125.9 | 7.0 | 5.0 |

With constant traffic: 208.8 to 133.6 MiB, 18.1 to 17.6 wakes/s. The code of tray and Start menu holds no repeating timer; I did not trace their 0.2 wakes/s.

Login, everything started at once (5 runs each, two sittings): desktop icons after 1517-2148 ms, now 923-1412 ms; CPU in the first
13 s 3.9-5.3 s, now 1.9-2.8 s. `hidpi --apply` 250 to about 155-220 ms CPU; Getting Started when switched off 195 to 35 ms.

## Tested
- Harness: 34 programs with and without the change have the same WM_CLASS, title and exit status. Window pictures are identical
  except for a random card deal, clock, free space, blinking caret, throbber and live graphs. Desktop picture identical.
- Harness: Explorer started through D-Bus (`org.paneless.Explorer`) opens My Computer.
- Harness: `pyrun-test.py`, 20 cases against python3 (arguments, exit codes, Ctrl+C, real asyncio, nested dialogs, threads): same.
- Harness: network tray through traffic, silence, unplugging and 20 signals at once; lock daemon with the setting switched on, saver
  dismissed with and without password; balloon start by D-Bus, idle exit, an open balloon is not cut off; HiDPI settings equal at 1x and 2x.
- Private D-Bus with a stand-in UPower and `pactl`: battery change, charger, volume, default device, program sound.
- NOT tested: a built ISO, a real login through LightDM, real NetworkManager/UPower/PipeWire, patch 11 against an ISO,
  patch 09 with a running Utility Manager (only its name matching).

## GTK modules
No patch. The five modules add nothing measurable to a program's start and about 0.05 ms per widget (10 ms for a window with 200).
Their hooks test the widget type first; `deskmenu` does nothing outside xfdesktop. `keys/` adds a sixth with five hooks: keep that order.

## Everything we start
| What | When | Stays? |
|---|---|---|
| Xsession.d 61-67, 90, 91 | login, before the session | no. 91 (`hidpi --env`) is the only one that starts programs: 10 ms |
| paneless-startmenu, -tray, -nettray, -screensaver-lockd, -session-sounds | login | yes |
| paneless-polkit-agent, -update-notifier (`pkginstall/`) | login | yes, two more GTK Python programs, not measured |
| pixelbook-tablet | login, eve only | yes; events, or an angle check every 2 s if the tablet switch is missing |
| paneless-hidpi, -rootcursor, -session-setup, -shell2-setup, -welcome, -wine-prefix | login | no |
| Explorer, file dialog portal, keyring prompter, balloons | on demand by D-Bus | leave when idle |
| pixelbook-amp-guard | boot, eve | yes; blocked in poll(), no idle cost. Not touched |
| pixelbook-setup, -tune, installer-branding/-strings | boot | no |
| paneless-reapply (3 min after boot), paneless-oe-update (daily) (`updatesafe/`) | timer | no |
| udev: drive letters, tablet switch, amp-guard | device events | no |

## Proposals only: stock services with no use on this laptop
Nothing is disabled. Updates, security and printing are not on the list.

| Service | Why | Care |
|---|---|---|
| ModemManager | no mobile modem in a Pixelbook | needed for a USB LTE stick |
| networkd-dispatcher | Python program that stays resident for systemd-networkd; we use NetworkManager | |
| sysstat (collects every 10 min) | writes statistics nobody reads | |
| cloud-init | server set-up | the installer may use it on first boot: only `touch /etc/cloud/cloud-init.disabled` after that |
| motd-news.timer, update-notifier-motd.timer | text for console logins | leave `ua-timer`: security updates |
| ayatana-indicator-application | our panel has no indicator plugin | 2 MiB, little to gain |
| blueman-applet and its tray | two Python programs, icons hidden by `network/` | probably the largest gain; `network/` starts it when pairing. Test pairing and reconnecting first |

## For evepower
- `pixelbook-tablet` without a readable tablet switch wakes every 2 s. At login it runs about 3 `xinput` processes per device.
- rsyslog writes the journal a second time to `/var/log`.

## For pkginstall
- `paneless-update-notifier` runs `apt-check` every hour, which is seconds of CPU on this laptop. Every 6 hours plus its file watch would do.
- Its two resident programs would each save about 10 MiB through `pyrun`: remove them from `KEEP` once tested there.

## To measure on the laptop
1. `systemd-analyze blame`, `systemd-analyze critical-chain graphical.target`; seconds from Log On to the desktop icons.
2. Idle power with `pixelbook-power-report` (`evepower/`), once normally and once with nettray and tray closed.
3. By eye: battery icon after plugging in, speaker icon after a volume key, network lights during a download, a balloon after joining
   Wi-Fi, password after the screen saver.
4. Bluetooth pairing without blueman-applet running.

## Tools
`perf/tools/`: `mklayer.sh`/`mkafter.sh` build the two versions, `ab.sh` compares start-up, `session.sh` + `measure.py` background
programs, `login.sh` login, `wmclass.sh` behaviour. `resync.sh`, `edit-build.py`, `mkpatches.sh` remake the patches after the tree changed.
