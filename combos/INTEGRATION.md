# combos/: Windows 2000 combo boxes and drop-down lists

QA round 3 #7: GTK3 combo boxes popped up as a menu over the field (menu mode centres the active
item on the field). cpl2 also reported the editable combo's arrow button drawn outside the field.

## What it does
- **GTK3 `paneless-combos.css`** (theme `gtk-3.0/`, imported after paneless-fixes.css, before filedlg's tooltips):
  - `combobox { -GtkComboBox-appears-as-list: 1; }`: GTK 3.24 still honours it (verified in gtkcombobox.c
    3-24 and in Xvfb). The list is a popup window opened directly BELOW the field, exactly the field's width,
    flipping above only when there is no room (GTK's own logic). Wrap-width (palette/grid) combos stay menus.
  - Closed field rebuilt to measured Win2K pixels: 21 px high, 2 px sunken frame (stacked inset box-shadows so the
    corners match DrawEdge, no mitred AA corners), white; arrow button 16x17 inside the right edge, raised,
    crisp 7x4 glyph (new `assets/combo-arrow*.png`, @2 = pixel-doubled), pressed only while the mouse is down;
    focused drop-down list text highlighted #0A246A inset 1 px; disabled grey.
  - Editable combo (GtkComboBoxText with entry): entry + arrow button now share ONE sunken frame (entry draws
    left/top/bottom, button top/right/bottom), undoing gtk-combobox.css's negative-margin hack.
  - Open list: 1 px black border, white, no menu padding, selection #0A246A / white, 2 px text indent.
- **GTK3 module `libpaneless-combos.so`** (`/usr/local/lib/paneless/combos/`, loaded via
  `/etc/X11/Xsession.d/65paneless-combos`, APPENDS to GTK3_MODULES after filedlg's 64, idempotent):
  - ypad 0 / xpad 1 on combo text cells -> 13 px items (Tahoma 8) like Win2K (GTK default 17 px);
  - lists with more than 8 items show 8 + a vertical scrollbar (GTK would show all of them up to screen height).
  - `PANELESS_REAL_COMBOS=1` disables it per app. Without the module the list still opens below (CSS only).
  - Source shipped next to the prebuilt .so (needs only GLIBC_2.4); chroot-setup rebuilds it if gcc + gtk3 headers exist.
- **GTK4 `paneless-combos.css`** (theme `gtk-4.0/`): GtkDropDown already opened below; now the field/arrow match GTK3
  pixel-for-pixel, the popover is flush under the field (no 2 px gap, no inner sunken well), 13 px rows, no
  check-mark column indent, navy selection.

## Integration
From the project root:
```
patch -p1 < combos/patches/01-chroot-setup-combos.patch   # copy combos/rootfs, build .so, @import (before filedlg block)
patch -p1 < combos/patches/02-build-stage-combos.patch     # stage combos/ into the chroot
```
Both dry-run clean against the current tree. The import is added before filedlg's block so
`paneless-tooltips.css` stays the last import in both gtk.css files.

## Apps checked
- cpl2 (`w2kdlg.combo` = Gtk.ComboBoxText), sounds' Shut Down dialog (Gtk.ComboBoxText): fixed by this.
- filedlg `DropCombo` (own DrawingArea + DropList popup at y + height): already opens below.
- explorer Address bar: Gtk.Menu `popup_at_widget(SOUTH_WEST->NORTH_WEST)`: opens below, but is styled as a menu
  (raised menu frame), not the 1 px black list. Not changed (explorer/ owns it).

## Evidence
`screenshots/compare-*.png` = before | ours | real (1x and 2x): open-shutdown, closed, open-entry, open-long,
gtk4-dropdown, plus `compare-zoom-open-8x.png` (field, arrow and list top, 8x pixel zoom vs real).
Harness: `tools/mktheme.sh` (composes the theme like chroot-setup), `tools/run.sh` (filedlg's Xvfb/bwrap harness),
`tools/shoot.sh` / `tools/shoot4.sh` (GTK3 / GTK4 test windows), `tools/compare.sh`.

## Remaining
- GTK4 GtkDropDown lists are not capped at 8 items (GTK hard-codes a 400 px max height; CSS cannot change it).
- Deprecated GTK4 GtkComboBox (tree popover of modelbuttons): opens below, but rows stay ~17 px.
- Hierarchical (tree-model) GTK3 combos now show an expandable list instead of submenus (Win2K has no such control).
- Not tested in the full ISO/VM (VNC :5 untouched); only under Xvfb with the build-tree theme and Ubuntu 26.04 userland.
