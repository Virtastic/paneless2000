# Round 21, consoles

Whole files: `rootfs/<part>/rootfs/...`. Patches (`patch -p1`, dry run clean against the tree of 2026-12-27) carry the text files only:
the pictures (`*.png`) and `usr/local/bin/regedt32` must be copied from `rootfs/`.

## Files
- **admintools, new**: `regedt32.py`, `selcomp.py` (Select Computer), `snap_sectmpl.py` (Security Templates, Security Configuration and Analysis),
  dlg/regedt32, dlg/netui2, dlg/els, dlg/mycomput, dlg/syssetup 1086, dlg/wsecedit (17), icons, `drive-c/WINNT/security/templates/*.inf` (own text)
- **admintools, changed**: hives (last write time, `read_all`/`take`), main (tool `regedt32`, its policy), mmcauthor (three snap-ins' entries, `askers`),
  devices, snap_devmgr, snap_sysinfo (drivers), snap_compmgmt, snap_events (another computer), helper
- **everyday**: help topic `regedt32.htm`

## Order and care
1. `admintools/rootfs/usr/local/bin/regedt32` is a **link to regedit** in the tree and becomes a program of its own. Remove the link first
   (`cp` would write through it into regedit), then copy. An update of an installed machine must do the same.
2. chroot-setup.sh, the line `chmod 0755 .../paneless-admintools-helper /usr/local/bin/{compmgmt,...,regedit,msinfo32}`: add `regedt32`.
3. `drive-c/WINNT/security` comes from admintools, the rest of `drive-c/WINNT` from branding: the folders only join, root 644/755.
4. No new package, no new polkit action: the helper's new words run under `org.paneless.admintools.helper` and ask for the password every time.

## Rights (helper)
- `driver-start NAME`, `driver-stop NAME`, `driver-startup NAME demand|disabled`. NAME must be an installed module of the running kernel and
  match `DRIVER_KINDS` (file systems, ppdev/lp, floppy/brd/nbd, mac_hid, dmi-sysfs, msr/cpuid). Everything else is refused: disks, graphics, input, sound, network.
- Stop: only with no user and no holder, `rmmod` without force. Start: only what was stopped here (`/run/paneless-admintools/drivers`) or belongs to the start.
- Disabled writes `/etc/modprobe.d/90-paneless-drivers.conf` (blacklist + install false per name); the file goes when the last one is Demand again.
  Refused for drivers in use, for file systems mounted or in fstab with all they are built on, and for drivers the system loads at the start:
  those sit in the initrd, and rebuilding it for this is a risk not worth taking (the page shows `System`, greyed).
  Way back without the window: delete that file.

## Found on the way
- A modal window that is made insensitive as a whole loses its modality in GTK 3: keys then reach the window behind it. selcomp greys the contents instead.
- winelook's `apply-look` writes its values again (HKCU\Console, WindowMetrics, ...) whenever the display scale changes: what the owner
  changed there in regedit or regedt32 is then gone. NOT changed. Without a change of scale a value stays over a restart (tested).
- The shared Font window (w2k/fontdlg.py): Alt+S does not move to Size, typed digits go nowhere; the mouse works. NOT changed.

## Test after merging
- `tests/drivers.sh` as root in a throw-away machine (tries the helper over every loaded module)
- by hand: Run: regedt32 (double click a value, Options > Read Only Mode, Security > Permissions); regedit still opens regedit
- devmgmt.msc: View > Show hidden devices, Non-Plug and Play Drivers > dmi_sysfs > Driver > Stop: once cancel the password, once give it
- compmgmt.msc and eventvwr.msc: Action > Connect to another computer
- mmc: Ctrl+M, Add: Security Templates, Security Configuration and Analysis; Open database, a new name, `setup security`, Analyze Computer Now: no red mark
