# Round 7, setup: our own Setup pages on the real installation engine

Until now the Setup welcome page was followed by the modern pages of the stock installer. Now all pages are Windows 2000's own GUI-mode
Setup wizard. They talk to the same engine the stock pages talk to (the subiquity server in the `ubuntu-desktop-bootstrap` snap, revision
589, socket `/run/subiquity/socket`). The snap is not changed, and every change to a disk is made by that engine.

## Files
| File | What |
|---|---|
| `rootfs/usr/local/lib/paneless/installer/setup-wizard.py` | the pages (GTK3) |
| `rootfs/usr/local/lib/paneless/installer/setup_engine.py` | the engine's API, the check of the plan, the progress |
| `rootfs/usr/share/paneless/installer/wizard/*.png` | art from the CD |
| `patches/01-paneless-setup.patch` | Welcome -> our pages -> stock pages when ours cannot be used; the switch |
| `patches/02-setup-backdrop.patch` | the background also stays under our pages; X greyed while files are copied |
| `patches/03-chroot-setup.patch` | file modes, bytecode |
| `tools/` | fake engine and its tests, VM driver with extra disks, `facts.sh`, `diffacts.py`, `compare.py` |

**Merge:** copy `rootfs/` into `installer/rootfs/`, then the three patches with `patch -p1` from the project folder.

**Switch:** `PANELESS_SETUP_STOCK=1` or a file `/etc/paneless/setup-stock` = stock pages (`PANELESS_SETUP_STOCK=0` wins over the file).

## Safety rules in the code
- Snap revision other than 589, not started by UEFI, unknown state, unknown answer, any API error before the confirmation: a box says that nothing
  was changed, the engine is restarted (it forgets our answers), and the stock pages open.
- The start stick is never listed. Disks that are mounted, write-protected, part of a group or too small are greyed. With more than one disk
  nothing is selected; only a click or an arrow/space key in the list selects.
- After the choice the engine's own plan is read and compared with the disk list from before: exactly the chosen disk is erased, every other disk
  is unchanged, there are exactly two new partitions (FAT32 `/boot/efi`, ext4 `/`), no encryption. It is read and compared again right before the confirmation.
- On the page "Erase the Disk", Back is the default button and Enter means Back.
- The password is hashed in memory (SHA-512 crypt, as the stock pages do). It is in no command line and no log.
- "Completing the Windows 2000 Setup Wizard" appears only when the engine says DONE.

## Proven
All in QEMU/UEFI with `final3.iso`; our files were copied into the running try-out session (no ISO was built with them).
"Same" = `tools/diffacts.py` on the lists in `logs/` (17 sections: partitions, fstab, encryption, users, groups, sudo, locale, keyboard, time zone,
host name, casper removed, snaps, apt sources, services, logon, boot, packages).

| Run | Result |
|---|---|
| 1. One empty disk, English, network | complete, restarts by itself, logs on with the password |
| Stock pages with the same answers | **all 17 sections the same as run 1**, all 1857 packages and versions included |
| 2. Two disks, start stick on USB, German / German keyboard / Berlin | complete, logs on; locale, keyboard, time zone, host name as chosen; data disk's SHA-256 unchanged; stick not listed |
| 3. No network, disk with a half-finished installation on it | complete in 7 min, logon accepted; no updates and no extra language packages, as expected |
| 4. **Final code**: two disks, start stick on USB, no network, half-installed disk | complete in 6 min, logs on, packages the same as run 3; data disk's SHA-256 unchanged |

| Case | Result |
|---|---|
| Nothing chosen with two disks | Next greyed; Alt+N, Enter and Tab do not choose. (Found and fixed: GTK selected the first disk by itself.) |
| Disk too small (4 GB) | greyed with "too small, Setup needs 11848 MB", stays all zeros |
| Disk in use | greyed "(in use)"; as the only disk: "cannot be installed on any of these disks" |
| Quit at each page before the confirmation (Prepare to Erase the Disk) | Yes returns to the desktop, 0 sectors written; No stays (No not tried on Erase the Disk) |
| Back on the first page / Esc on Welcome | Welcome page again / desktop |
| Empty name, no password, two different passwords, user name with space / capital / `root` / empty, bad or empty computer name | each one refused with a message, page stays |
| Other snap revision, no snap, no socket (after 120 s), engine gone at Next, Advanced button | stock pages open, with background and title bar |
| `PANELESS_SETUP_STOCK=1`, the file, `=0` over the file | work |
| Engine fails while copying (its `rsync` killed, twice) | "Setup Was Not Completed" with the engine's error, never "completed" |
| Test passwords in logs | not found in `/var/log`, `/etc` of runs 1 to 3 |
| 2x (2400x1600) | every page before the end crisp, same proportions (`shots/*-2x.png`) |
| `tools/test_engine.py` (fake engine) | 30 of 30, incl. a plan for the wrong disk, another disk touched, encryption, an extra partition, a plan changed after it was shown, error 500 at each address |

The code of the engine part did not change between run 2 and the end except for the text of an error. The pages got small changes after the
quit tests (text heights, focus, list typing), so quitting was tried again only at the Account and Disks pages after that.

## Not tested
- A real Pixelbook, its eMMC/NVMe disk, touch, Wi-Fi ("Wireless..." opens our network window; the VM has no Wi-Fi card).
- A disk with a real Windows or ChromeOS on it (only our own half-finished installation, ext4 and FAT32).
- An ISO built with these files. RAID, LVM, BitLocker disks (by rule: not offered, or stock pages).
- Legacy BIOS start: by rule the stock pages.
- Power loss while copying. The stock pages behave the same.

## Open
- After a failed installation the disk stays in use until the computer restarts; the page says so. (The first text said "run Setup again", which was wrong.)
- A new snap revision in the source ISO turns our pages off (stock pages open) until `REVISIONS` in `setup_engine.py` is changed after a new test.
- The existing Welcome page has the older grey and a plain title bar; our pages have the desktop's colours.
- The stock slide's line about `install-games` is not in ours: the real page size has room for three lines.
- "Organization" is greyed: nothing in the system keeps it.

## Recommendation
Every proof the brief asks for exists, so our pages are the default in patch 01. Before release: one complete installation from a built ISO in the VM.
To go back to the stock pages for everybody, create the empty file `/etc/paneless/setup-stock` in the build.
