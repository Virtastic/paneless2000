# popups/: windows and notices that open by themselves

## Merge

1. tray/ is in the tree since about 10:54 and its `paneless-tray` already imports `popups/traywatch.py` (hardware icon, critical
   battery, disk warnings). Until popups/ is merged it only prints an error for the missing module and shows none of these.
2. Apply `patches/01` to `05` (`patch -p1`, each clean alone and in sequence against the tree of 10:54):
   - 01 `filedlg/.../paneless-balloon`: asks `balloon_rules.py` before it shows a notice; stays alive while a message box is open.
   - 02 `theme-fixes/.../paneless-msgbox-module.c`: no empty title bars; the hand-made windows of system-config-printer, nm-applet
     and the PPTP password window get the message box layout. chroot-setup.sh must compile it (theme-fixes/apply.sh or the module
     step does today); the prebuilt `.so` in theme-fixes/ is older than its source.
   - 03 `plymouth/paneless.script`: messages, disc-check percentage.
   - 04 `pixelbook-tablet`: Windows 2000 keyboard when the screen is folded over.
   - 05 `build.sh`, `chroot-setup.sh`: stages and copies `popups/rootfs`, compiles the password-window module and the schemas.
3. `popups/rootfs` must come after branding/ (two of its catalogs, xfce4-power-manager and xfce4-session, are extended here),
   everyday/ and filedlg/. If `branding/l10n/*.po` changes, run `tools/build_l10n.py` again.
4. If a patched file changes before the merge: edit `work/patched/...` and run `tools/mkpatches.sh`.

No package is added. No new process stays resident: the watcher runs inside paneless-tray and reacts to D-Bus signals; the free
space of the disks is read every 10 minutes (one statvfs per disk), as Windows did.

## What is in rootfs/

| File | Purpose |
|---|---|
| `/usr/local/bin/zenity`, `popups/zenity-w2k` | "End Program" for hung windows (marco calls zenity with an option zenity 4 refuses: in the stock image a hung window could not be closed at all). Other zenity calls go to /usr/bin/zenity |
| `popups/balloon_rules.py` | wording of notices; low battery, failed standby and safe removal become message boxes; texts it does not know pass unchanged |
| `popups/traywatch.py`, `hotplugdlg.py`, `popdlg.py` | Unplug or Eject Hardware, Unsafe Removal, Critical Battery, Hard Disk Failure, Disk Low/Full, System Standby Failed |
| `popups/gcr-prompter`, `paneless-prompt-module.c`, two D-Bus services | keyring and SSH key password windows |
| `onboard/` theme, layout, `94_paneless-popups.gschema.override` | On-Screen Keyboard |
| `locale/en_US/*.mo` | words of nm-applet's, the VPN's, the printer's and Onboard's windows |
| `xdg-xubuntu/autostart/user-dirs-update-gtk.desktop` | switches off "Update standard folders to current language?" |

## Tests

All in the harness (bubblewrap + Xvfb, the image's own files, scale 1 at 1280x1024 and scale 2 at 2400x1600). `tools/t-every.sh`
runs most of them; `t-hotplug.sh`, `t-safe.sh`, `t-offer.sh`, `t-critical.sh`, `t-letters.sh` and `notices.sh` are separate.
Pictures: `shots/before`, `shots/1x`, `shots/2x`; side by side: `compare-*.png` (`tools/mkcompare.sh`). Stand-ins on the system bus: UPower, UDisks2, logind (`tools/mock_system.py`),
NetworkManager (`tools/mock_nm.py`). Real: marco with a stopped program, xfce4-power-manager, gnome-keyring-daemon, ssh-add,
cupsd with a printer that fails, system-config-printer-applet, plymouthd (X11 renderer), Onboard.

References: `refs/osk-real.png` and `refs/connect-real.gif` are real screenshots. No screenshot was found of the other windows;
`refs/tpl-*.png` are drawn by `tools/mkrefs.py` from the positions and words in the Windows 2000 dialog resources.
SOURCES: `refs/SOURCES.md`.

Checked besides the looks: the charger closes the battery boxes; a charge that drops straight to critical shows only the
Critical Battery box; a letter typed while a box opens does not answer it (with keys/ loaded), Alt+letter does; End Now ends
the stopped program; the balloon service stays while its box is open and leaves afterwards; Stop, then unplug, gives no
"Unsafe Removal". Open point: in 2 of 14 fresh starts at scale 2 the first Critical Battery box was not on screen after
2.5 s. This was before the last change to `balloon_rules.py`; it did not happen in the 11 later starts, and the cause was not found.
Watch for it on the real machine.

## Not tested

- Nothing on a Pixelbook or in a VM: real battery, lid, USB stick, printer, failing disk, boot and shutdown screens.
- nm-applet asking by itself: libnm only talks to a NetworkManager run by root, so the same dialogs were opened directly.
- Snap, firmware and Extended Support notices: their real texts were sent with notify-send, not by snapd or fwupd.
- "This computer could not be locked" and xfce4-session's error texts: words exist in the catalogs, windows not opened.
- Blank CD: thunar-volman's burn question is switched off in the image's settings; no disc could be simulated.
- Boot messages at 2400x1600: the X11 renderer of plymouthd does not go that large.

## Known gaps

- OpenVPN's password window is GTK 4: words are changed, but it keeps Cancel/OK order, a small icon and a minimize button.
- On-Screen Keyboard: no menu bar, the Windows flag is grey (Onboard draws key pictures in one colour), an extra key hides the
  docked keyboard.
- A crashed program just disappears; there is no Dr. Watson window (it would need a crash handler).
- A long disk check shows no percentage at boot: systemd no longer reports it to the boot screen.
- The keyboard map decides the number pad's names: with Num Lock off they read hm, pup, end...
- Captive portals and Bluetooth pairing are handled by network/, the administrator password and updates by pkginstall/,
  Print Screen by keys/; not touched here.
