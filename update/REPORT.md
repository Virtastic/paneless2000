# What was tested, and what was not (2026-12-23)
All in virtual machines (QEMU/KVM, UEFI). **Nothing was run on the real Pixelbook.** Release 1 = final11, 2 = final12, 3 = trial13, "4" = trial15 or a made-up release (`tests/synthetic.py`).

The machine to update: final11 installed by its own Setup, then used: a second account, own wallpaper and taskbar height, a letter on the desktop, a program from the archive, a downloaded `.deb`, a Wi-Fi profile, changed files in
`/etc` (one of them ours: the boot menu's time-out), all of Ubuntu's updates including a newer kernel.

## Results
| What | Result |
|---|---|
| Size | 1+2 to 3: 4.7 MB; 1 to 2: 0.8 MB; 1+2+3 to trial15: 5.1 MB |
| Release 1 and an updated release 3 to **trial15** (its `xfdesktop4` was built again under the same version) | all of the image's 43,017 files of ours are there, but for the owner's one; the rebuilt package arrived; the task buttons' new order reached an account that had the old default stored |
| By hand in final11: double click, its own wizard, password once, our wizard, Finish restarts | works at 1280x800 and at 2400x1600; about a minute altogether |
| Updated final11 against a **fresh installation of trial13**, file by file, both with Ubuntu's updates | packages the same; 25 differences, all explained below |
| The same against the image's own list of its files (`tests/against-list.py`) | 42,986 the same, 1 different: the boot menu file that the owner had changed (kept; the new one lies beside it as `.dpkg-dist`) |
| 1 to 2 to 3 against 1 to 3 | the same |
| Remove (3; 3 then 2; the made-up 4) against the state before | the same, but for files that a machine writes by itself (clock drift, random seed, printer notes, the order inside dpkg's file lists) and the start files, which are made again |
| Power cut during installation, 15 times at 13 places from the first file to the boot menu | the next start went on by itself before the logon screen (25 to 55 s) and ended the same as without a cut |
| Power cut during removal, 10 times at 8 places | the same, after one fault found and repaired: a package that was cut off while dpkg unpacked it was left half there |
| `kill -9` of the engine, 7 times, once with the wizard open | started again at once, finished; the wizard went on showing progress |
| A file that cannot be replaced | all put back at once; after a power cut: put back at the next start. The message at the next logon was looked at with a hand-made marker |
| Damaged file; 20 % battery and no charger; full disk; Cancel while archiving; window gone; another account talking to the engine; an older file; the same file again | refused or stopped with a clear text, nothing changed |
| Machine that says it is a Pixelbook (DMI "Eve"), 2400x1600 | speaker profile still the reviewed one after update and removal, limiter service active, the kit's copies unchanged |
| Made-up release: a rebuilt package with the **same version**, a new package with a service and its own user, a diversion over a file of a program that the owner installed, an alternative, removed files and folder | all arrive, all go again (the new system user stays) |
| Account settings: old default stored, own value, nothing stored; two accounts | changed / kept / follows the new default |
| Patched package installer (`patches/`), on an updated machine | newer file: password, then our wizard directly; older file: refused before the password |

Comparison pictures: `compare-extract/welcome/options/progress/done.png` (left the real `update.exe`, right ours): window sizes are the same (one pixel less on the "Extracting Files" box). More in `screenshots/`.

## The 25 differences to a fresh installation
The owner's own traces (his files in `/etc`, his Wi-Fi profile); files that are made once per machine (certificate, clock keys, cloud-init's notes, font cache stamps, Setup's log, swap file); an empty documentation folder of xfdesktop4;
`/etc/default/grub`, where the newer Setup writes three kernel words that `09_paneless` adds by itself on an updated machine (checked in `/proc/cmdline`).

## Repaired while testing
- Same version, other build was not noticed (only version numbers were compared). Now contents decide.
- Removal: old boot files and a theme size stayed in `/boot`; a half-unpacked package after a cut; "done" came a moment before a restart was allowed again; a temporary file stayed after a failed replacement.
- Removal: new folders with folders in them stayed behind, empty (seen with trial15). Repaired last: checked with `tests/test-undo-order.py`, **not** again in a machine.
- System users were made after the files, and not at all if a group of that name existed.
- A weak charger that does not keep up now counts as "on battery" below 50 %.

## Not tested
- The real Pixelbook: its battery, eMMC, firmware, real sound. Power cuts were a killed virtual machine: the disk kept everything that it had confirmed; a real disk that lies about that is not covered.
- Steam, Flatpak programs and Wine folders of the owner were not in the test machine. The update does not touch `/home`, `/var/lib/flatpak` or packages that are not ours.
- A separate `/boot` partition, an encrypted disk, other languages.
- A package that is taken out of the image in a later release, and a diversion that goes away: the code is there, no release has one.
- Real Windows 2000 pictures of Service Pack 4's wizard in full quality were not found; the reference is the same program with Service Pack 2 of Windows XP (`refs/SOURCES.md`). The headings are a little thinner than there. There is no licence page: there is no licence text to show.
- Setup's checksums find damage, not forgery: `ONLINE.md` proposes a signature.
