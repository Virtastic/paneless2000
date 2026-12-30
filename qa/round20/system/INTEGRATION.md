# qa/round20/system: System Properties > Advanced, device status

Files: `rootfs/<part>/rootfs/...` are whole files, `patches/<part>.patch` the same as patches against the tree (`patch -p1`).
Any order; no change to chroot-setup.sh, no new package. The new files belong together: do not merge one part alone.

| Part | Files | What |
|---|---|---|
| admintools | libexec/paneless-admintools-helper | new actions `paging-file <MB>`, `optimize applications|services`; `startup-options` takes a system id as third word |
| admintools | polkit org.paneless.admintools.policy | `auth_admin_keep` -> `auth_admin`: the password every time, for ALL actions of this helper |
| admintools | devices.py, snap_devmgr.py | true device states; `devmgmt --device SYSPATH` opens a device's Properties |
| admintools | snap_sysinfo.py, dxdiag.py | paging file without zram |
| grub | 42_paneless_f8 | writes /boot/grub/paneless-systems (id, title; world-readable, no secrets); an unticked list stays off with several systems |
| cpl2 | paneless_pagefile.py (new) | the one place that counts paging files |
| cpl2 | hwinfo.py (new), mouse.py, telephon.py, printers.py | Hardware pages, modems, scanners |
| shell3 | sysdlg.py | Performance Options, Virtual Memory, Startup and Recovery |
| cplreal | mmsys.py, dlg/sysdm/DIALOG_41.txt (new), strings.txt | Sounds > Hardware on the original page; template and texts |
| toolsreal | perfdata.py | commit counters as Task Manager counts, paging file without zram |
| shellfolders, shellnet | hdwwiz.py, driveprops.py | status sentences |

Must stay executable: the helper and 42_paneless_f8.

**Two files are also changed in `qa/round20/consoles/`: `paneless-admintools-helper` (its `disk-check`) and `driveprops.py`.** Copying whole
files would lose one side: use the patches there. Merged on 2026-12-27 with `diff3 -m`: no conflict, both results parse; not run together.

## Decisions
- Linux gives a paging file one size at once. The Maximum is what is allocated; Set shows it in both fields. Text 130 ("will only
  grow to the available free space") therefore never appears.
- 500 MB must stay free (Windows: 5). A size is refused while more is paged out than fits in memory.
- Typing 0 removes the file and its fstab line, after Windows' warning. Making it again restores the same line.
- The file is resized in place: an active paging file cannot be replaced. A power cut leaves the old or the new size, never a system
  that does not start. A cut while making a new one can leave an unused /swap.img; the next Set takes it over.
- Only C: can hold the file; other built-in drives are listed and greyed.
- Kernels are not offered as "operating systems": the start menu hides them, F8 has Last Known Good, and a fixed one would stop updates.
- Other systems are looked for when Windows is installed (Ubuntu's rule for os-prober), not later.

## Test after merging
1. System > Advanced > Performance Options > Change: set another size, OK, password; System Information shows it; restart, still so.
2. Same, but cancel the password: nothing has changed.
3. `update-grub` on an installed machine: /boot/grub/paneless-systems has one line; Startup and Recovery opens, list greyed.
4. An updated machine: the update engine runs grub-mkconfig because 42_paneless_f8 changed; look for the same file.
5. Device Manager: disable and enable the sound card; Sounds > Hardware shows the same status.
6. Pixelbook, by hand: Device Manager must show no new yellow marks (sound, Wi-Fi, SMBus, touchpad). Not testable here.
7. The try-out session from the ISO: Virtual Memory greyed. Only simulated here.
8. `qa/smoke/every.py`, `arguments.py`, `buttons.py`: NOT run here, and shared code changed (`mouse.py` `hardware_page`, `devices.py`).

## Open
The start menu itself shows another system as "Windows Boot Manager (on /dev/vdb1)" (os-prober's text, compare-start-menu.png).
Startup and Recovery leaves the bracket out.

## Applications / Background services (main session, 2026-12-27)
Helper action `optimize applications|services`: systemd's processor share of `system.slice` is 300 for the services, else the standard (100, the same as the
desktop's). Applications is the state every machine is in already, so nothing changes for anybody who does not touch it; the X server lies in `system.slice` too.
Test windows that ask for a password from Start > Run, not from the serial console: outside the logged-on session the password box does not come up.
