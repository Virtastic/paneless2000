# hidpi2: 2x leftovers (tray gap, caption/taskbar icons, bilinear bitmaps)

Apply from the project root. All five patches pass `patch -p1 --dry-run` against the current tree
(checked after deskmenu/ and games2/ were merged, with games2's marco +paneless3 and the new build.sh/chroot-setup.sh):
```
for p in hidpi2/patches/*.patch; do patch -p1 < "$p"; done
```
- Patch 04 stages and installs the prebuilt debs and `hidpi2/rootfs/`. No other manual step is needed.
- Patch 04 changes `chroot-setup.sh` so that marco is installed from `hidpi2/marco/debs` (+paneless4) instead of `games2/marco/debs` (+paneless3).
- +paneless4 carries 1001 (helpbtn), 1002 (wmpolish) and 1003 (games2), plus the new 1004.

References: `refs/` (guidebookgallery, copied from qa/refs; see refs/SOURCES.md).
Compares: `compare/compare-0*.png`, all in 2x device pixels next to real Win2K nearest-x2. Raw grabs are in `compare/raw/`.

## 1. Tray: 17 px gap and 1 px line before the clock (xfce4-panel patch 2002, CSS patch 05)
**Root cause (measured):**
- The systray plugin packs its hidden-items arrow button (`XfceArrowButton`) after the icons, in a GtkBox with spacing 1.
- `systray.c` gives the button `gtk_widget_set_size_request(button, 16, -1)`. A size request floors the width, so the theme's `min-width: 0; opacity: 0` cannot shrink it.
- The button is shown as soon as any item is hidden. network/ hides nm-applet and blueman, so it is always shown.
- Harness proof: the plugin's XEmbed socket is 40 device px wide (20 logical) with only the speaker icon. Adding one hidden `nm-applet` tray icon makes it 74 px (37 logical): +17 = 1 spacing + 16 button.
- qa's VM shot fits this exactly: the grey line is 34 device px after the speaker, which is the button's last column.
- It is not the paneless-tray sockets. They are correctly 32x32 device px.

**Fix:**
- Patch `2002_paneless-systray-no-arrow.patch` keeps the arrow hidden always. Win2K has no such button, and hidden items stay hidden.
- It is built into `xfce4-panel 4.20.7-1+paneless1` together with item 2. Patch 04 installs the debs and runs `apt-mark hold xfce4-panel libxfce4panel-2.0-4`.

**Found while measuring (patch 05, CSS only).** Win2K centres the time in a fixed-width area: "1:15 PM" and "12:12 PM" give the same box, 73 px from the speaker to the box edge.
- Before, ours was 63 px wide and followed the text width.
- `#clock-12 label { min-width: 46px; margin-left: 3px; }` makes it 73 px. Text now starts 19 px after the speaker (Win2K: 20) and ends 16 px before the edge (Win2K: 16).

## 2. Caption and taskbar icons at 2x = the 16 px icon doubled (marco patch 1004, xfce4-panel patch 2001)
- **marco** (`ui/theme.c`, `draw_op_as_surface` META_DRAW_ICON):
  - At scale 2 the frame asks for a 32x32 device-px icon. That is larger than the 16 px mini icon, so stock marco took the 32/48 px `icon` and shrank it.
  - 1004: when the requested size is exactly mini icon × window scale (>1), it draws the mini icon scaled with GDK_INTERP_NEAREST.
  - `hidpi2/marco/build-marco.sh` is games2's script plus 1004, versioned +paneless4. Debs are in `hidpi2/marco/debs/` (SHA256SUMS).
- **xfce4-panel tasklist** (`tasklist-widget.c`):
  - It called `xfw_window_get_icon(window, 16, scale)` and got the 32 px art.
  - 2001: at scale >1 it takes `xfw_window_get_icon(window, 16, 1)` and doubles it, nearest-neighbour. The copy is cached on the source pixbuf, so the call stays transfer-none.
  - The same applies to group buttons and drag icons.
  - Build script: `hidpi2/xfce4-panel/build-xfce4-panel.sh` (Ubuntu source in `source/`, sha256-checked). Debs are in `debs/`.
- **Scale 1** takes the unchanged code paths: both changes are gated on scale > 1.
- **Verified by template match** (`tools/match.py`) against `Win2K/16x16/apps/org.xfce.mousepad.png`:
  - 2x caption and taskbar icon: 0 of 840 opaque pixels differ from the 16 px art doubled.
  - Before the change: 810 of 840 differed.
  - 1x: 0 of 210 differ, same as stock.

## 3. App-drawn bitmaps scaled bilinear at 2x (patches 01-03 + `paneless_crisp.py`)
**Main cause, cpl2:** `cplbase.scale_factor()` read only `GDK_SCALE`.
- The session scales through xsettings, so `GDK_SCALE` is unset there, and every cpl2 bitmap was loaded 1x and blown up bilinear by GTK.
- This covers the mouse picture, the jack-in-the-box, w2kdlg icons and the Display monitor. qa's harness ran with GDK_SCALE=2, which hid it.
- Patch 01:
  - It falls back to the screen's monitor scale.
  - `pixbuf()` stays 1x by default. Window icons, list views and icon views use it, and @2 pixbufs there would have shown at double size.
  - `surface()` and `paint()` use the @2 file, or a nearest-neighbour doubled copy.
  - `display.py` builds the monitor and preview at device scale.
  - The Users list and the Printers icon view draw their pixbufs crisp.
  - The Add/Remove Programs row icons are crisp.
- **Shut Down / Log Off** (patch 02): the icon used IconSize.DIALOG (48). Win2K's is 32 px, so `set_pixel_size(32)` lets GTK pick the theme's `32x32@2` (exact doubles).
- **Patch 03**, from grepping `set_from_pixbuf` / `cairo_set_source_pixbuf` / `"pixbuf"` columns in our Python apps:
  - Help (hh.exe): toolbar, contents tree, and inline images in the text renderer.
  - paneless-tray: volume and power popup bitmaps.
  - Media Player: toolbar icons.
  - The Command Prompt's own caption icon.
- `hidpi2/rootfs/usr/lib/python3/dist-packages/paneless_crisp.py`: a shared helper that makes nearest-doubled surfaces with the device scale, and a cell-data function for pixbuf columns.
  - Every import is guarded, and the old code stays as the fallback.

## How tested
- Host Xvfb :61 at 2400x1600. The ISO's three squashfs layers are unpacked to /var/tmp/paneless-hidpi2/root and run with bwrap.
- The session uses real xsettings scale 2 (`paneless-hidpi --apply`, no GDK_SCALE): xfsettingsd, marco, xfce4-panel, paneless-tray.
- A fake hidden `nm-applet` GtkStatusIcon reproduces the arrow.
- The new debs are unpacked into that root. Debs were built in a separate copy (`broot`) with build-deps from the Ubuntu archive, via `unshare --map-auto` + chroot.
- Scripts are in `tools/` (run, restart, shoot, shot1, grab, cols.py, match.py).
- Measurements were taken by column scan (`tools/cols.py`).
- No VM was used: host RAM was tight, and the Xvfb harness reproduced everything.

## Not done / notes
- The live-VM check of the grey line was not repeated: the harness has no NetworkManager, so paneless-nettray can't run. The line sits exactly on the removed button's last column (see 1).
- The Shut Down icon is now the right size and crisp, but the theme's `system-shutdown` art is a plain monitor. Win2K's is msgina's computer with a base unit. That needs an icons/ asset.
- Not changed: Task Manager's Applications list (wnck mini icons) and the Mouse Pointers list (cursor images are already device-size).
- The filedlg balloon still scales foreign app icons bilinear, which is fine for non-Win2K art.
- `paneless-cpl`'s own wallpaper preview is bilinear (photo scaling, as before).
- If `theme-fixes` ships the systray "collapse arrow" CSS, it is now redundant but harmless.
