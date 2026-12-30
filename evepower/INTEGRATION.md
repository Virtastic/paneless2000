# evepower: Pixelbook 2017 (EVE) drivers, battery settings, measurement tool

Nothing here has been measured on the laptop. Every effect below is an estimate until the owner runs `pixelbook-power-report`.

## Merge
1. Patches, from the project root, in this order (each also applies alone):
   `for p in evepower/patches/0*.patch; do patch -p1 --dry-run < $p && patch -p1 < $p; done`

   | Patch | File | What |
   |---|---|---|
   | 0001 | `pixelbook/.../tlp-91-pixelbook-eve.conf` | S3 sleep; PCIe power states as the firmware set them |
   | 0002 | `rootfs/usr/local/sbin/pixelbook-setup` | calls `pixelbook-power-defaults` after the TLP file (EVE branch) |
   | 0003 | `build.sh`, `chroot-setup.sh` | stages and copies `evepower/rootfs/` right behind `pixelbook/rootfs/` |
   | 0004 | `pixelbook/.../pixelbook-check` | warns on s2idle, a lid that only locks, a missing Wi-Fi card |
   | 0005 | `pixelbook/.../pixelbook-tablet` + `.conf.example` | keyboard light off after 30 s idle or while folded |
   | 0006 | `pixelbook/HARDWARE.md` | corrects suspend, lid, wake, thermald and Wi-Fi rows |
   | optional | `rootfs/etc/tlp.d/90-paneless-pixelbook.conf` | other PCs: drops forced `powersupersave`. Not EVE, so it is your call |
2. `evepower/tests/run-tests.sh` (without `--patched`) must then end with 0 failed.

Apply in any order with `updatesafe/patches/0001-0003` and `linuxapps/patches/01,03` (both orders dry-run clean).
`perf/` and `keys/` had no patches yet when this was written: if either changes `pixelbook-tablet`, dry-run 0005 again.

## Files
- `/usr/local/bin/pixelbook-power-report`: the measurement tool. Changes no setting. Writes only its own result files.
- `/usr/local/sbin/pixelbook-power-defaults`: `--apply` (default), `--revert`, `--status`. Does nothing unless DMI says Eve.
- `/usr/share/pixelbook-kit/paneless/README-power`: notes for the owner. `firefox-pixelbook-eve.js`: AV1 off.

## Undo, one line each
| Change | Undo |
|---|---|
| Lid sleeps; sleep after 5 min and dim after 2 min on battery; Firefox without AV1 | `sudo pixelbook-power-defaults --revert` |
| S3 sleep | `sudo sed -i 's/^MEM_SLEEP/#&/' /etc/tlp.d/91-pixelbook-eve.conf`, restart |
| PCIe states | `sudo sed -i 's/^PCIE_ASPM_ON_BAT=.*/PCIE_ASPM_ON_BAT=powersupersave/' /etc/tlp.d/91-pixelbook-eve.conf && sudo tlp start` |
| Keyboard light timeout | `keyboard_light_timeout = 0` in `~/.config/pixelbook-tablet.conf`, log off and on |

## Tests
`XFCONF_ROOT=<dir with the image's xfconf> evepower/tests/run-tests.sh --patched`: 88 passed, 0 failed.
- Tested in a sandbox or with fake /sys and /proc: the report tool, power-defaults (apply, twice, revert byte for byte,
  live session, other PC), pixelbook-setup end to end, the new pixelbook-check lines.
- Tested with the image's real programs: xfconfd reads the new defaults and the user's choice wins; TLP 1.8 writes `deep`
  and `default`; Firefox 162 stops offering AV1 and keeps VP9.
- Tested on a real X server (Xvfb): the keyboard light timer.
- `pixelhw/tests/run-tests.sh`: 72/0 before and after the patches.
- NOT tested: anything on a Pixelbook, a real suspend, `SetBrightness` on the real keyboard light, a built ISO.

## For the main session
- `guide/`: tell the owner to check the firmware version before installing. Older than MrChromebox-2603 can mean no Wi-Fi card.
- `cpl2/` Power Options: when plugged in it shows "standby after 20 min", but nothing sleeps then. The battery column is true now.
- With idle sleep, a long download or copy on battery stops after 5 minutes without input, unless the program inhibits it (video players do).
- `README-power` needs no menu entry; `pixelbook-check` points to the report tool.
