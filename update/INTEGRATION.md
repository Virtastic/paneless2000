# Merging update/
Nothing in the image has to change for the first update: release 1 (final11) is recognised by its files. These lines are for the images from now on.

1. `build.sh`, beside the other `rsync` lines: `rsync -a "$HERE/update/RELEASE" "$STAGE/update/"` (with `mkdir -p "$STAGE/update"` before it)
2. `chroot-setup.sh`, right before the `updatesafe` block (that block stays last):

       log "update: release number of this image"
       N=$(cat "$S/update/RELEASE"); install -d /usr/share/ment2k
       printf 'RELEASE=%s\nNAME=Update Rollup %s\nBUILT=%s\n' "$N" "$((N-1))" "$(date +%F)" > /usr/share/ment2k/release

   Raise `update/RELEASE` before each image that goes to a machine. It is 3 now (final11 = 1, final12 = 2, trial13 = 3): **the next build is 4.**
3. Package installer (opens an update directly, without its own wizard first; refuses an older one before the password; an update can be opened again after Cancel or removal):

       (cd pkginstall/rootfs && patch -p1 < ../../update/patches/pkginstall-update-files.patch)

4. Services window: two lines for `admintools/rootfs/usr/share/ment2k/services.tsv` (tabs):

       ment2k-update	Windows Update Setup	UpdateSetup	Installs an update of Windows 2000 while its wizard is open.
       ment2k-update-resume	Windows Update Setup (Restart)	UpdateResume	Finishes or takes back an update that was interrupted.

5. After the build: `README.md`, step 3 (make the update, keep `releases/N.json.xz`).

The image itself does **not** contain the setup program: it comes with each update file and leaves with the last one that is removed. So a mistake in it can be corrected by the next file.
`/usr/share/ment2k/release` is written by the build and by the update only; do not add it to updatesafe's lists.

New on a machine that took an update: package `windows-2000-update`, `/usr/lib/ment2k/update/`, `/usr/share/ment2k/update/`, units `ment2k-update.service` (only while a wizard is open) and
`ment2k-update-resume.service` (does nothing without `/var/lib/ment2k/update/pending`), polkit action `org.ment2k.update.run` (administrator's password each time), `/etc/xdg/autostart/ment2k-user-update.desktop`,
`/usr/lib/ment2k/arp.d/update`, `/var/lib/ment2k/update/` (archive), `/var/log/svcpack.log` (= `C:\WINNT\svcpack.log`).
