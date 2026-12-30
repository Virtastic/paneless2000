# gtk4/ - PANELESS for GTK 4 + libadwaita

A Windows 2000 classic theme for GTK4 and libadwaita apps (zenity, baobab, gnome-font-viewer,
simple-scan, transmission-gtk, any AdwDialog / AdwAlertDialog). It matches the GTK3 PANELESS theme.

The base is the upstream Chicago95 GTK4/libadwaita port (grassmunk/Chicago95,
`Theme/Chicago95/gtk-4.0`, GPL-3.0). It is recoloured from the Win95 palette to Win2K, and every
Windows 2000 difference sits in one file, `gtk-paneless.css`, which is imported last.

## Contents

```
theme/gtk-4.0/
  gtk.css             palette (Win2K system colours), libadwaita variables, imports
  gtk-dark.css        @import gtk.css  (Win2K has no dark mode; dark requests look identical)
  gtk-widgets.css     \
  gtk-containers.css   |  Chicago95 partials, recoloured to Win2K
  gtk-lists.css        |
  gtk-menus.css        |
  gtk-adwaita.css     /
  gtk-paneless.css      Win2K deltas (edit this one first)
  settings.ini        no animations / overlay scrollbars, aliased hinted Tahoma 8, decoration layout
  assets/             76 PNGs + 76 @2 pixel-doubled twins (via -gtk-scaled), generated
test/
  make_assets.py      regenerates assets/ from MENT2K gtk-3.0 assets (Pillow)
  gtk4_test.py        GTK4/Adw widget sampler (modes: main menu popover dropdown alert message
                      prefs plain extras filechooser; flags --dark --up --dump)
  gtk3_test.py        GTK3 reference sampler
  shoot.sh            runs one app on an Xvfb display and screenshots it
screenshots/          before-*, after-*, zenity-*, compare-*, gtk3-reference-*, after-hidpi-2x-*
```

## Install (chroot-setup.sh / rootfs)

1. Copy the theme directory into the system PANELESS theme, next to the existing gtk-2.0 and gtk-3.0:

   ```sh
   install -d /usr/share/themes/PANELESS/gtk-4.0
   cp -a gtk4/theme/gtk-4.0/. /usr/share/themes/PANELESS/gtk-4.0/
   ```
   Or put it at `rootfs/usr/share/themes/PANELESS/gtk-4.0/`. It must sit inside the same theme
   directory as `index.theme`. Paths in the CSS are relative (`assets/...`, `gtk-*.css`).

2. Make libadwaita load it. libadwaita ignores `gtk-theme-name`, so it only loads a custom theme
   through the environment variable. The project already sets this globally; keep it:
   ```
   # /etc/environment.d/90-paneless.conf  (or /etc/environment)
   GTK_THEME=PANELESS
   ```
   Plain GTK4 apps (not libadwaita) also honour `GTK_THEME`. It overrides `gtk-theme-name` for both.
   `GTK_THEME=PANELESS:dark` loads `gtk-dark.css`, which is the same theme.

3. Font rendering (needed for authentic, crisp Tahoma). GTK >= 4.16 defaults to
   `gtk-font-rendering=automatic`, which renders unhinted, anti-aliased text, and on some renderers
   drops 1px stems. The theme's `settings.ini` sets manual, aliased, full hinting. GTK reads that
   file only from the theme's own folder when it is selected through settings, so ship the same
   keys system-wide as well:
   ```ini
   # /etc/xdg/gtk-4.0/settings.ini
   [Settings]
   gtk-theme-name = PANELESS
   gtk-font-name = Tahoma 8
   gtk-font-rendering = manual
   gtk-hint-font-metrics = true
   gtk-xft-antialias = 0
   gtk-xft-hinting = 1
   gtk-xft-hintstyle = hintfull
   gtk-xft-rgba = none
   gtk-enable-animations = false
   gtk-overlay-scrolling = false
   gtk-decoration-layout = icon:minimize,maximize,close
   ```
   On Xfce, xfsettingsd's XSettings beat settings.ini for the Xft keys and the font name. Set them in
   xfconf too, in the session setup:
   ```sh
   xfconf-query -c xsettings -p /Xft/Antialias -n -t int -s 0
   xfconf-query -c xsettings -p /Xft/Hinting   -n -t int -s 1
   xfconf-query -c xsettings -p /Xft/HintStyle -n -t string -s hintfull
   xfconf-query -c xsettings -p /Xft/RGBA      -n -t string -s none
   xfconf-query -c xsettings -p /Gtk/FontName  -n -t string -s "Tahoma 8"
   ```
   `gtk-font-rendering` has no XSetting, so it must come from `/etc/xdg/gtk-4.0/settings.ini`.
   If the `fonts/` workstream decides on anti-aliased Tahoma, change only these keys; the CSS doesn't depend on them.
   Tahoma comes from `fonts-wine` (`/usr/share/fonts/truetype/wine/tahoma.ttf`). Without it the
   font falls back to `Tahoma, "MS Sans Serif", "DejaVu Sans"`.

4. Do NOT symlink the theme into `~/.config/gtk-4.0/gtk.css`. That file is the *user* stylesheet.
   It loads on top of the theme with higher priority, and libadwaita apps would then load the theme
   twice. Leave `~/.config/gtk-4.0/` empty, or use it only for a `settings.ini` copy if per-user
   overrides are wanted.

5. Optional, recommended for HiDPI (Pixelbook at 2x). Nothing is needed: GDK_SCALE=2, or Xft.dpi
   with GDK_SCALE, picks the `@2` assets automatically. Bevels are 1 logical px = 2 device px,
   which is the exact doubling Win2K would produce. Checked at GDK_SCALE=2 on 2400x1600
   (`screenshots/after-hidpi-2x-*.png`).

To regenerate the assets after changing a PNG in PANELESS gtk-3.0:
`python3 gtk4/test/make_assets.py /usr/share/themes/PANELESS/gtk-3.0 gtk4/theme/gtk-4.0/assets` (needs Pillow).

## Testing it yourself

```sh
Xvfb :91 -screen 0 1280x800x24 -nolisten tcp &
# shoot.sh expects a scratch XDG tree with share/themes/PANELESS -> this theme; adjust SP at its top
GTK_THEME=PANELESS test/shoot.sh PANELESS out.png -- python3 test/gtk4_test.py main
GDK_SCALE=2 test/shoot.sh PANELESS out2x.png -- zenity --question --text=Hi
```
Use `GSK_RENDERER=gl` (shoot.sh's default). GTK 4.24 renamed `ngl` to `gl`.

## What was verified (Xvfb, GTK 4.24, libadwaita 1.10, zenity 4.2.2)

- No CSS parser warnings for gtk.css or gtk-dark.css.
- The libadwaita named colours resolve to the Win2K palette (window_bg #d4d0c8, view_bg #fff,
  accent/selection #0a246a, borders #808080). The forced-dark colour scheme renders identically.
- Buttons (raised; pressed = inset with the label shifted 1px; default/suggested = black ring;
  dotted focus), entries, spin buttons, closed combos/dropdowns (white field + raised arrow
  button), check/radio (original MENT2K PNGs, recoloured), scales, block progress bars, group
  boxes (etched frame with the label in the line), notebooks, tree/list views (navy selection,
  raised column headers), scrollbars (dithered trough, raised thumb, arrow end-caps), tooltips
  (#ffffe1, black border).
- CSD windows: the Win2K 4px outer frame is pixel-exact; the caption bar is the #0a246a -> #a6caf0
  gradient (grey when backdrop) with white bold Tahoma and Win2K min/max/close caption buttons.
- Menus: popover menus and menu bars with the raised frame, navy highlight, etched separators and
  submenu arrows; the menubar item uses classic hot-tracking. Dropdown lists have a 1px black
  frame on white.
- AdwAlertDialog / AdwMessageDialog render as Win2K message boxes (caption bar, 75px buttons,
  default ring); AdwPreferencesWindow, AdwTabBar, AdwBanner, AdwToast, ActionBar, navigation
  sidebar, StatusPage.
- zenity: question, info, warning, error, entry, list, progress, forms, scale, calendar. The
  GtkFileChooserDialog was checked as well.
- 2x HiDPI with the @2 assets.

## Known limitations / remaining gaps

- **Real apps** baobab, gnome-font-viewer, simple-scan and transmission-gtk are not installed on
  the build host. Only zenity and the test samplers were exercised. Check them in the ISO/VM (qa/).
- **Caption title is centred.** libadwaita centres the AdwWindowTitle and CSS cannot left-align it
  reliably. The same applies to the AdwAlertDialog heading. Win2K titles are left-aligned next to
  an icon, and there is no window icon in a CSD header.
- **Headerbars with buttons or a subtitle** are taller than the Win2K 18px caption, because app
  widgets live in the headerbar. Most apps under marco use SSD (marco draws the frame), and then
  this does not matter.
- **AdwAlertDialog buttons** stretch across the dialog width when it is narrow (libadwaita layout,
  not CSS).
- **Scrollbar arrows** are drawn but cannot be clicked (GTK4 removed scrollbar steppers).
- **No compositor (marco without picom):** popovers are opaque rectangles because the frame is
  painted on the popover node. The reserved tail strip becomes face-coloured padding inside the
  menu frame (a few px of extra margin on the side facing the button) instead of a black band.
- **Switch (GtkSwitch)** has no Win2K equivalent; it is drawn as a sunken well with a raised knob.
- **Symbolic icons** (headerbar, entries) are monochrome GNOME symbolics. Their look depends on the
  icon theme (icons/ workstream), not on this CSS.
- Animations and the spinner are disabled (settings.ini + CSS), as in Win2K.
- Deliberate palette choice per brief: selection #0a246a and dark shadow #404040 (real Win2K
  defaults). GTK3 PANELESS uses #000080 / #000000. If exact GTK3 parity is wanted instead, change
  the `@define-color` / `--` values at the top of `gtk.css` and the ring colour in make_assets.py.
- The comments in the Chicago95 partials still talk about Win95 / #c0c0c0. The live values are the
  Win2K ones.

## License / credits

Based on Chicago95 (grassmunk, GPL-3.0) and the MENT2K gtk-3.0 assets. Keep the GPL notice when
shipping.
