# Merging update/
Nothing in the image has to change for the first update: release 1 (final11) is recognised by its files. These lines are for the images from now on.

1. `build.sh`, beside the other `rsync` lines: `rsync -a "$HERE/update/RELEASE" "$STAGE/update/"` (with `mkdir -p "$STAGE/update"` before it)
2. `chroot-setup.sh`, right before the `updatesafe` block (that block stays last):

       log "update: release number of this image"
       N=$(cat "$S/update/RELEASE"); install -d /usr/share/paneless
       printf 'RELEASE=%s\nNAME=Update Rollup %s\nBUILT=%s\n' "$N" "$((N-1))" "$(date +%F)" > /usr/share/paneless/release

   Raise `update/RELEASE` before each image that goes to a machine. It is 3 now (final11 = 1, final12 = 2, trial13 = 3): **the next image that goes to a machine is 4.** (trial14 and trial15 have no number and were never given out.)
3. Package installer (opens an update directly, without its own wizard first; refuses an older one before the password; an update can be opened again after Cancel or removal):

       (cd pkginstall/rootfs && patch -p1 < ../../update/patches/pkginstall-update-files.patch)

4. Services window: two lines for `admintools/rootfs/usr/share/paneless/services.tsv` (tabs):

       paneless-update	Windows Update Setup	UpdateSetup	Installs an update of Windows 2000 while its wizard is open.
       paneless-update-resume	Windows Update Setup (Restart)	UpdateResume	Finishes or takes back an update that was interrupted.

5. After the build, for release 4:

       update/make-update --out Windows2000-Update-4.deb 1 2 3 NEW.iso

   Keep the new `update/releases/4.json.xz` with the project. Tried with trial15: 5.1 MB, 7 packages, 1 account setting (`sort-order` 4 -> 0, found by itself; `user-steps.json` can stay empty).
   One try in a machine is advisable after the merge (`tests/vm/cut.sh used11 NAME DISPLAY none`): install, then remove; the last repair (order of removed folders) was not run in one.
6. Repository: `update/` can go in whole (about 5 MB, most of it `releases/` and pictures). `tests/vm/` holds paths of this PC, no password.

The image itself does **not** contain the setup program: it comes with each update file and leaves with the last one that is removed. So a mistake in it can be corrected by the next file.
`/usr/share/paneless/release` is written by the build and by the update only; do not add it to updatesafe's lists.

New on a machine that took an update: package `windows-2000-update`, `/usr/lib/paneless/update/`, `/usr/share/paneless/update/`, units `paneless-update.service` (only while a wizard is open) and
`paneless-update-resume.service` (does nothing without `/var/lib/paneless/update/pending`), polkit action `org.paneless.update.run` (administrator's password each time), `/etc/xdg/autostart/paneless-user-update.desktop`,
`/usr/lib/paneless/arp.d/update`, `/var/lib/paneless/update/` (archive), `/var/log/svcpack.log` (= `C:\WINNT\svcpack.log`).

## Good to know while merging
- **Same version, other build:** `make-update` and the setup compare the contents of packages, so a rebuilt `xfdesktop4 ...+paneless1` reaches machines that have the first `+paneless1`. When the `.deb` in `*/debs` is not the build
  in the image, the tool says so with `!!` and packs the one from the image. A higher version number is still the better habit: Windows Update and people see only that.
- A new generated folder (`installer/theme16`) belongs to Setup and is left out by `rules.json` (`/usr/local/lib/paneless/installer/` is "live"); look at the `--list` output once.
- Found on the way, not mine to change: `paneless-reapply`'s recipe `30-libreoffice-start` reports "LibreOffice does not start" whenever `/usr/local/bin` comes first in PATH, because `soffice` is then our own wrapper.
  Harmless (the settings are put back), but it runs at each dpkg call and does not test what it wants to. Calling `/usr/bin/soffice` in the recipe should fix it (not tried).
- Setup copies the kernel words of the ISO (`loglevel=1 systemd.show_status=false vt.global_cursor_default=0`) into `/etc/default/grub`; an updated release 1 does not have them there. No difference in effect: `09_paneless` adds them.
- Text for the owner's guide: `GUIDE-TEXT.txt`.
