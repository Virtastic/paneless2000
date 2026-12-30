# gaps2: last Win2K fidelity gaps (default button ring, yad captions, GRUB shell)

Apply everything from the project root. All three patches pass `patch -p1 --dry-run` against the current tree:
```
for p in gaps2/patches/*.patch; do patch -p1 < "$p"; done
cp gaps2/work/combos/libpaneless-combos.so combos/rootfs/usr/local/lib/paneless/combos/libpaneless-combos.so   # required, see 1
cp gaps2/work/theme-fixes/libpaneless-msgbox.so theme-fixes/rootfs/usr/local/lib/paneless/theme-fixes/       # optional, see 2
```
No build.sh or chroot-setup.sh change is needed.

References are in `gaps2/refs/` (guidebookgallery Shut Down Windows, Run and Logon Message shots, plus toastytech's NTLDR boot screen, copied from qa/ and dlgbuttons/).
Compares are in `gaps2/compare/`.

## 1. Default push button: 1 px black frame (patch 01)
**Root cause.** The theme already had a `button.default` rule. In Shut Down Windows, though, GTK3 never put `.default` on OK.
GTK3 makes every GtkButton `receives-default`. When the focus is on the drop-down list, that is GtkComboBox's internal GtkToggleButton, so the default state moved to it, and OK lost its frame.
Win2K keeps the frame on OK while a drop-down list, check box or radio button has the focus. The frame moves only when another push button gets the focus.
- `combos/.../paneless-combos-module.c` (the GTK3 module that is already loaded for every app): sets `receives-default=FALSE` on the combo's internal buttons and on every GtkCheckButton/GtkRadioButton.
  As a side effect, Enter on a focused check box now presses the default button, as in Win2K. `gtk_window_activate_default` sees a focus widget that doesn't receive the default.
- Fixed the order of the ring's shadows in GTK3 `paneless-fixes.css` and GTK4 `gtk-paneless.css`. GTK paints inset box-shadows in list order, last on top.
  Before, the outer bottom/right edge was #808080 and the corners were wrong. Now each pixel matches real Win2K: K frame, white top/left, #404040 bottom/right including the top-right and bottom-left corners, #808080 inner shadow.
- Probe results (GTK3, OK/Cancel dialog), as has_default for OK / Cancel:

  | Focus on | Before | After |
  |---|---|---|
  | combo | False / False | True / False |
  | check box | True / False | True / False |
  | Cancel | False / True | False / True |
  | combo again | False / False | True / False |
- **The .so must be replaced.** chroot-setup recompiles the module only if the GTK3 headers exist, and the image has none. `gaps2/work/combos/libpaneless-combos.so` was built on the host with `-fno-stack-protector` and only needs GLIBC_2.2.5.
- Compares:
  - `compare-01-default-button-shutdown-2x.png`: real | before | after, Shut Down Windows at 2x.
  - `compare-02-default-button-zoom-1x.png`: the OK button at 6x, 1x pixels.
  - `compare-03-default-button-2x-and-gtk4.png`: 2x device pixels, which are exactly doubled and crisp, and GTK4 at 1x.

  The pixel dumps of our 1x OK button and the real one are identical, apart from the text sitting 1 px lower. That is font metrics, not the ring.
- How it was tested: Xvfb on the host (GTK 3.24.52 / 4.24.2). It used the PANELESS theme extracted read-only from the built ISO, the image's Tahoma bitmap fonts, and `sounds/.../shutdown-dialog.py` with only its art path redirected. The host has no Win2K icon theme, which is why a generic power icon appears.

## 2. yad dialogs: Close button only (patch 02)
Under marco, a non-transient DIALOG-type window keeps Minimize (see dlgbuttons/INTEGRATION.md). Only the Motif functions remove it.
`theme-fixes/.../paneless-msgbox-module.c` is the header-free GTK3 module that already does this for GtkMessageDialog.
When `g_get_prgname()` is `yad`, it now also overrides `realize` for every top-level GtkWindow and sets `MOVE|CLOSE`. It adds `RESIZE` when the window is resizable, and skips popups such as menus and combo lists.
`PANELESS_DIALOG_CLOSE_ONLY=1` forces the same for any other app. Other programs are unaffected; this was checked with the same mock under a different prgname.
theme-fixes/apply.sh rebuilds this .so in the chroot with gcc, so the prebuilt copy in `gaps2/work/` is only needed if you want the tree's copy updated too.
- Tested with the image's own marco (patched helpbtn build) and Redmond97 Millennium/PANELESS themes, run in bwrap over the Ubuntu 26.04 userland on Xvfb.
  - The app was a yad stand-in: GtkWindow, DIALOG hint, not resizable, prgname "yad". yad itself is installed only by paneless-games-install, and neither the image nor the host has it.
  - Before: `_NET_WM_ALLOWED_ACTIONS` included MINIMIZE, and the caption showed `_ X`.
  - After: `_MOTIF_WM_HINTS = 0x1, 0x24` and no MINIMIZE, so the caption shows `X`.
  - Compares: `compare-04-yad-caption-1x.png` and `compare-05-yad-caption-2x.png`. The text is monospace only because of the harness fonts.
- yad ≤ 0.40 used GtkDialog. That is also a GtkWindow, so it is covered. `yad --notification` has no top-level window.

## 3. GRUB: no shell / editor on the ISO (patch 03, ISO grub.cfg + loopback.cfg only)
**What actually reaches a prompt (tested on the built ISO):**
- **Before:** `c` gives the `grub>` shell (also from the F8 menu and from loopback.cfg). `e` gives the entry editor, and its Ctrl-C/F2 gives the shell.
- Esc alone at the OS list, at the F8 menu, and hammered from power-on never left the menu.
- After F8 → Safe Mode with Networking, Esc shows "Press any key to continue...". The command line is also what GRUB falls back to when a menu returns into an empty one.

**Fix.** `apply-iso.py` gains `lock()`:
- `set superusers="paneless-locked"` + `export superusers`. That user has no password, so nobody can ever authenticate. It is exported so the F8 submenu and the `configfile` re-entries keep the lock.
- `--unrestricted` on every `menuentry`/`submenu`: 17 in grub.cfg and 15 in loopback.cfg, including the verbatim "Boot from next volume" and "UEFI Firmware Settings" entries.

The result: `c`, `e` and the command-line fallback only show GRUB's `Enter username:`. Esc or Enter at that prompt says Access denied and returns to the menu. There is no path to `grub>`.

**Trade-off.** That `Enter username:` text screen is not Win2K either, but stock GRUB 2.14 can't silently ignore `c`/`e`.
GRUB's failed-login delay doubles on each failure (1 s, 2 s, 4 s ...), so mashing `c` costs seconds.

**Tested:**
- `grub-script-check`, from Ubuntu 26.04's grub-common run in bwrap, passes on:
  - the built ISO's grub.cfg/loopback.cfg with `lock()` applied
  - the stock Xubuntu ISO's grub.cfg/loopback.cfg run through the patched apply-iso.py
- QEMU/KVM + OVMF on VNC :14 with private vars in /var/tmp/paneless-gaps2. The VM booted the ISO's own signed grubx64.efi and the NTLDR theme. The harness is `gaps2/work/grub/esc-test.py` and the scenarios are esc, f8esc, nested, nestedslow, earlyesc, bootkernel and loopback.
  - The OS list, F8 menu, Safe Mode w/ Networking (red footer) and Return all work.
  - The default entry loads and starts the ISO kernel without any login prompt (`work/grub/serial-after-bootkernel.log`; it panics only because the test initrd is empty).
- Compares:
  - `compare-06-grub-c-e-esc-before-after.png`: top row before (`grub>`, editor, Press any key), bottom row after (Enter username: ×3).
  - `compare-07-grub-after-menus-still-work.png`.

**Installed system: not changed, on purpose.** I couldn't make it safe in the time:
1. The installed ESP stub (`EFI/ubuntu/grub.cfg`) loads `/boot/grub/grub.cfg` with `configfile`. Esc at the top menu therefore returns into the stub's empty menu, and GRUB opens `grub>`.
   `superusers` set inside grub.cfg doesn't help: that env context is closed on return. This is most likely the "Esc repeatedly → grub>" you saw.
2. A lock there would also make the stock os-prober/UEFI-firmware/fwupd entries restricted. That can be worked around with `menuentry_id_option="--unrestricted --id"`.

Proposed fix, not done:
- At the top of 09_paneless's output, re-enter with `normal "${prefix}/grub.cfg"` behind an exported guard variable. The menu then runs at nesting level 0, where GRUB ignores Esc.
- Restore `$default` on the second pass: 00_header consumes `next_entry` on the first pass.
- Add the lock and the id-option trick as above.

This needs a real grub-mkconfig + stub boot test before shipping.

## 4. 2x tray gap / grey line: not done
Findings so far:
- Both tray icons come from `paneless-tray` inside the systray plugin (plugin-1). The panel is `... separator, systray(1), clock(12)` (theme-fixes xfce4-panel.xml), so no pulseaudio plugin sits in between.
- In `qa/hidpi/shots/13-tray-patched.png` the grey 1-device-px line is ~114 device px into the tray box, about 34 px after the speaker icon. The clock text starts ~26 device px after it.
- Suspect: xfce4-panel's collapsed hidden-items ">" button. paneless-fixes.css sets it to opacity 0 and min-width 0, but a GtkButton can't shrink below its 16 px arrow image. Alternatively, an XEmbed socket of paneless-tray sized in device px at GDK_SCALE=2 leaves an unpainted 1 px edge.
- To confirm, run xfce4-panel at scale 2 under the GTK inspector, or in the VM. I didn't get to a panel harness within the time box.
