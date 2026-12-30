# sessionfix: unattended live shutdown + quiet ~/.xsession-errors

Apply from the project root (each patch is independent, `patch -p1 --dry-run` was clean against the tree):

```
patch -p1 < sessionfix/patches/01-live-shutdown-noprompt.patch   # build.sh (1 line + 2 comment lines)
patch -p1 < sessionfix/patches/02-gtk3-css-parse-clean.patch     # chroot-setup.sh (3 lines) + new theme-fixes/gtk3-css-clean.py
```

Both need an ISO rebuild (`sudo ./build.sh`). Nothing else in the tree changes.

## 1. Live shutdown/restart waited for Enter

**Cause:** casper's `casper.service` runs `/usr/sbin/casper-stop` at `final.target`. When `/cdrom` sits on a
removable device (USB stick, CD), it prints `Please remove the installation medium, then press ENTER` through
`plymouth message`, ejects, and blocks in `plymouth watch-keystroke`. Our Plymouth script does not draw
messages, so the machine sat forever on "Please wait... Windows is shutting down" until someone pressed Enter.

**Fix:** casper-stop skips the prompt when `noprompt` is on the kernel command line. build.sh's grub sed now adds
`noprompt` next to `layerfs-path=... hostname=WIN2K-PRO`. It covers every `linux /casper/vmlinuz` line in
`grub.cfg` and `loopback.cfg`: the normal, VGA mode and F8 entries. `grub/iso/apply-iso.py` copies kernel lines
verbatim (checked by running build.sh's sed and `grub/iso/apply-iso.sh` on the stock 26.04.1 configs: 3/3
entries in each file keep `noprompt`). The flag sits before `---`, so the installer does not carry it into the
installed system's grub. Installed systems are unaffected anyway: casper-stop exits at once without
`/run/.casper-boot`.

**Verified** in a QEMU/OVMF VM (VNC :12) booting the current ISO with the cdrom attached (`/dev/sr0`,
removable=1, so it takes the same path as a USB stick). The kernel and initrd were extracted from the ISO and
booted with the exact grub cmdline, plus or minus `noprompt`:
- without `noprompt` (today's ISO): Start > Shut Down > OK showed "Please wait..." and was still on it after
  92 s. It powered off only after Enter was sent (reproduces the bug).
- with `noprompt`: Shut down powered off **12 s** after OK, and Restart reset the VM **13 s** after OK
  (`-no-reboot` turns the reset into a QEMU exit). No key was pressed. The Win2K "Please wait... Windows is
  shutting down" screen stayed up until the end in both cases.

## 2. ~/.xsession-errors noise

**Cause of the warnings:** every GTK3 process (marco, xfce4-session, panel, xfsettingsd, Thunar, Mousepad, ...)
re-parses the PANELESS gtk-3.0 theme and printed the same 23 `Theme parsing error` warnings. They come from upstream
Chicago95/PANELESS CSS that GTK 3 does not support:

| file | what GTK rejected |
|---|---|
| gtk.css:22, :105 | `@define-color selected_tiltebar_color linear-gradient(...)`, and `wm_title_focused mix(@selected_tiltebar_color)`, which only referenced it (neither color is used) |
| apps/xfce.css | `max-height`, `width`, the `widget[id^="launcher-"]` rule (GTK has no attribute selectors), `border-left: solid inset 4px` and `solid -1px` (x2), `-gtk-icon-transform: scale()` |
| apps/whiskermenu.css | `display` (x2), `max-height`, `position`, `top`, `width`, `height` |
| apps/thunar.css | `max-height`, `min-height: 10px !important`, `-gtk-enable-tree-lines`, `font-weight: 1px`, `border-image: none !important` |
| gtk-buttons.css:136 | `width: 16px` |
| apps/lightdm-gtk-greeter.css:59 | the `#content_frame input[type=...]` rule (attribute selector) |

**Cause of the blank lines:** GLib's default log writer (`g_log_writer_format_fields`) puts a `"\n"` before every
WARNING/CRITICAL message when the output is not a terminal. So each warning wrote 2 lines. Removing the warnings
removes their blank lines too. The few remaining blank lines belong to the few remaining non-CSS GLib warnings.

**Fix:** `theme-fixes/gtk3-css-clean.py` deletes exactly those declarations and rules from
`/usr/share/themes/PANELESS/gtk-3.0`. `gtk-3.22`/`gtk-3.24` are symlinks to it. GTK already discarded each of
them (a bad declaration is dropped, a bad selector drops its rule), so the rendering is unchanged. It runs at the
end of chroot-setup.sh, after every other step that edits the theme CSS (combos, filedlg tooltips, alttab, ...).
It prints `!! gtk3-css-clean: no match ...` if upstream CSS changes, and never fails the build.

**Verified:**
- Parser: with the built theme from the current ISO, Mousepad, Thunar, Catfish, Atril, Parole,
  xfce4-appfinder, xfce4-screenshooter and Mousepad Preferences each print 23 theme warnings before the fix and
  0 after. Harness: `sessionfix/tools/css-shots.sh` = filedlg/tools/run.sh under Xvfb with the Ubuntu 26.04
  userland.
- Pixels: 17 windows were captured with the original and the cleaned theme. The 8 GTK3 windows above plus Thunar
  Preferences and 7 zenity (GTK4) dialogs were captured at scale 1 and again at scale 2 (2x). `compare -metric AE`
  counted **0 changed pixels** in every GTK3 window at scale 1. At scale 2 the only differences were content
  that changes by itself, and the same differences show up between two runs with the original theme:
  - Thunar's status bar "Free space: 163.0/161.8 GiB" (the host disk filling up)
  - a GTK4 zenity text cursor blinking (GTK4 does not use these files)

  Tables: `evidence/pixdiff-1x.txt`, `evidence/pixdiff-2x.txt`.
- Live VM (current ISO): the 6 cleaned files were copied over `/usr/share/themes/PANELESS/gtk-3.0`, then the
  session was logged off and on. Counts are ~/.xsession-errors after one log off/on:

  | | lines | blank | theme warnings |
  |---|---|---|---|
  | original theme | 1337 | 632 | 622 |
  | cleaned theme | 96 | 12 | 1 |

  The one left is `<data>:61:30 GtkMenuItem:arrow-spacing is deprecated`, from paneless-startmenu's own inline
  CSS, not the theme. Screenshots were taken in both sessions, at 1280x800:
  - the "Log On to Windows" greeter
  - the desktop
  - the Start menu, and Start > Programs
  - My Computer (Explorer)
  - the Shut Down dialog
  - a desktop icon's context menu

  They are identical (0 changed pixels) once the taskbar clock is masked. The only other difference is the
  mouse pointer sprite on the desktop shot.

## What remains (not changed here)
- Other lines in ~/.xsession-errors are stock or app noise, a few each per login:
  - `has_option: command not found` from /etc/X11/Xsession.d (x11-common scripts sourced by lightdm-session)
  - PyGObject DeprecationWarnings from paneless-tray (Gtk.StatusIcon) and paneless-welcome (set_wmclass)
  - blueman, thunar-volman and `_NET_*` startup messages
  - one `<data>` deprecation (`GtkMenuItem:arrow-spacing`) from an app's own inline CSS, not the theme

## Files
- `patches/01-live-shutdown-noprompt.patch`, `patches/02-gtk3-css-parse-clean.patch`: the deliverables
- `new/theme-fixes/gtk3-css-clean.py`: the same script that patch 02 creates, for review
- `tools/css-shots.sh`: before/after window capture under Xvfb (`css-shots.sh THEME_DIR OUT [scale]`;
  RES/WAIT env vars)
- `evidence/`:
  - shutdown frame strips: before = stuck, after = 12 s shutdown and 13 s restart
  - pixel-diff tables
  - ~/.xsession-errors counts before/after
  - the VM states montage
- The VM files are in /var/tmp/paneless-sessionfix (launch.sh boots the ISO's kernel with `APPEND=...`, VNC :12).
  The VM is shut down.
