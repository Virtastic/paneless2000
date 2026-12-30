# Hibernate and UPS (round 22, `power`)

**Merge.** Copy `rootfs/PART/rootfs/` over the same part (links too: `cp -a`), or apply `patches/*.patch` where another agent changed the same
file, and take the files without a patch as they are. `plymouth/paneless.script` and `plymouth/rendered/*.png`
go to `plymouth/` (theme folder of the image), `HARDWARE.md` to `pixelbook/`. `tools/` stays here. `box-*.rgb` and the pages are made from the
original's pictures, like `win2k-boot-band.png`: same licence note.

**Order in `chroot-setup.sh`.** 1. Copy `rootfs/` (the masks in `/etc/systemd/system/nut*` must be there first). 2. `apt-get install -y
--no-install-recommends nut-server`. 3. `rm -f /etc/avahi/services/nut.service`. 4. The start files are built after the Plymouth and dracut
files are in place, as now. 5. `updatesafe` last, as now. Nothing is enabled: `paneless-ups` and `paneless-hibernate-boot` are switched on by their windows.

**Updated machine.** Same files, same package (`SYSTEMD_OFFLINE=1` tested), then `systemctl daemon-reload`, `update-grub` and `dracut` for the
kernels (the start menu and the "Resuming Windows..." page). If the last two are forgotten nothing breaks: ticking the box does both.
Until the owner ticks the box or selects a UPS nothing behaves differently, and "Hibernate" is not offered, as today.
Power schemes saved before get the CD's hibernate times, which count only while hibernation is on.

**What is where.** `libexec/paneless-hibernate` (root: on, off, prepare, finish, boot, standby), `paneless_hiber.py` (can it, is it on, room),
dracut module `74paneless-hibernate` (compares the file's stamp with drive C before C is mounted, then lets the kernel read it), `grub.d/09_paneless`
(starts the kernel that wrote the file), `libexec/paneless-ups` (service), `paneless_ups.py` (settings, checks), `popups/upswatch.py` (messages, shutdown).

**Why a stale picture cannot be used.** The header holds mount count, last mount and last check of C and of the other fixed drives, and the kernel.
Any other start changes them; the picture is thrown away before C is mounted. Proven with a start that wrote and one that only read.
The file goes into use only while the computer hibernates, so a resized paging file, a moved file or a new kernel cannot make it wrong:
all is looked up again each time, and any doubt is a message and a computer that stays on.

**Decision for the owner (not made here).** Ubuntu's own rule (`com.ubuntu.desktop.rules`) forbids hibernation to everybody but root. An earlier
state of this work lifted it with a polkit rule while the box was ticked; that is a password-free rule, which the brief forbids, so it was taken
out. Now Shut Down > Hibernate and the power button ask for the password each time (`paneless-admintools-helper hibernate now`), and the lid, the
sleep button and the battery alarm go to standby. "System hibernates" works without anybody there: it is part of the standby service, which root
runs, and is there only while the box is ticked. If the owner wants the original's behaviour, a rule that answers YES to
`org.freedesktop.login1.hibernate` for the active local user is enough: the windows notice it (`paneless_hiber.alone()`). Not in the delivery.

**Turn it on (owner's guide).**
1. Control Panel > Power Options > Hibernate, tick "Enable hibernate support", Apply, password. About half a minute.
2. Save everything, close all programs. Start > Shut Down > Hibernate, password. The laptop turns itself off.
3. Press the power button: "Resuming Windows...", then "Computer Locked".
4. If it starts normally instead, or something does not work after waking: untick the box and tell us; nothing else changes.
5. Works well? Then choose Hibernate for the power button (Advanced) or a time for "System hibernates" (Power Schemes).
6. UPS: Power Options > UPS > Select, maker, model, port (USB for a USB cable), Finish; Configure; Apply, password.

**Test after merging.** Tick and untick (file C:\hiberfil.sys comes and goes, hidden in Explorer), hibernate with unsaved text, start, unlock;
F8 during the next start must offer the menu; `systemctl --failed` empty; `/etc/polkit-1/rules.d` without a file of ours; no `nut*` unit running, port 3493 closed, none in Services; UPS page says
"The UPS service is currently stopped."; Services shows "Uninterruptible Power Supply", stopped.
With the simulated UPS: drop-in `Environment=PANELESS_UPS_TEST=/path/file.dev` for `paneless-ups.service`, see `tests/`.

**Differences that stay.** The bar does not move while the kernel writes or reads (no program runs then); it shows the steps before.
A power cut while the picture is READ loses the session (the kernel marks it used first), the drive is not harmed; Windows 2000 asked to try again.
For about 3 seconds after waking light-locker's own "This session is locked" page is seen, as after standby today.
"Configure..." of the critical alarm picks a program file; the original opened a scheduled task. The program runs as the user who chose it, 30 s at most.
A UPS that never said "mains power" since the service began cannot shut the computer down in the first 5 minutes: a wrong signal line must not
lock the owner out.
