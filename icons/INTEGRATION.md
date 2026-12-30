# Installing the Win2K icon overlay

Deliverable: `icons/theme/Win2K/`. It is a GTK icon theme with `Inherits=Idk2k,hicolor`, and contains 506 icon names in
16/22/24/32/48 px plus 16/22/24/32/48 @2 HiDPI directories (70 `Type=Fixed` directories, about 730 KB).
Aliases are **relative symlinks**, so copy with `cp -a` or `rsync -a`, never with a command that dereferences links.
Run every command below inside the image chroot (for example from `chroot-setup.sh`) as root.

## 1. Install the theme

```sh
SRC=<project>/icons/theme/Win2K
rm -rf /usr/share/icons/Win2K
cp -a "$SRC" /usr/share/icons/Win2K
rm -f /usr/share/icons/Win2K/BUILD-LOG.tsv          # optional; not used by GTK
```

## 2. Repair Idk2k (needed: upstream bugs, see AUDIT.md)

```sh
cd /usr/share/icons/Idk2k
# 1,154 zero-byte PNGs and 47 dangling symlinks make GTK draw blank icons instead of
# falling back to a valid size or to the next theme:
find . -type f -size 0 \( -name '*.png' -o -name '*.svg' \) -delete
find . -xtype l -delete
# Inline comments are invalid in index.theme; this line currently makes GTK look for
# themes named "hicolor #", "WhiteSur", "Tela-purple", "Numix":
sed -i 's/^Inherits=.*/Inherits=hicolor/' index.theme
```

(Optional, purely cosmetic: running Idk2k's own `win2k_icons.awk` is **not** needed, because the overlay already
covers every name it would change.)

## 3. Rebuild icon caches

```sh
for t in Win2K Idk2k hicolor; do gtk-update-icon-cache -f -t /usr/share/icons/$t; done
```

`gtk-update-icon-cache` follows the symlinks. The cache format is shared by GTK3 and GTK4.

## 4. Make Win2K the default icon theme

In `rootfs`/`upper`, edit `/etc/xdg/xdg-xubuntu/xfce4/xfconf/xfce-perchannel-xml/xsettings.xml`. Also edit
`/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xsettings.xml` if the build ships one, and any `/etc/skel/.config/xfce4/...` copy:

```xml
<property name="IconThemeName" type="string" value="Win2K"/>
<!-- in the Gtk group, optional: -->
<property name="FallbackIconTheme" type="string" value="Idk2k"/>
```

For an existing session or user, set it at runtime (for example in `paneless-session-setup`):

```sh
xfconf-query -c xsettings -p /Net/IconThemeName -s Win2K
```

Anything else that names `Idk2k` should point at `Win2K` instead: the LightDM GTK greeter's `icon-theme-name` in
`/etc/lightdm/lightdm-gtk-greeter.conf`, and `gtk-icon-theme-name` in any `/etc/gtk-3.0/settings.ini` or
`/etc/gtk-4.0/settings.ini`. Idk2k **must stay installed**, because it is the parent theme.

## 5. HiDPI (Pixelbook at 2x) and Windows 2000 icon sizes

The `@2` directories are used when GTK runs with integer scale 2 (`/Gdk/WindowScalingFactor = 2` in xsettings,
or `GDK_SCALE=2`). They contain nearest-neighbour 2x copies of the 1x art (48@2 is the native 48 doubled, or the
native 32 tripled), so the icons stay pixel-crisp instead of being smoothed.
Verified with GTK3: `computer` at 48@2 resolves to `48x48@2/places/computer.png`, and `audio-volume-high-symbolic` at 16@2
resolves to `16x16@2/status/...`.

Recommended sizes for the Windows 2000 look (logical px):

| Where | Setting | Value |
|---|---|---|
| Desktop icons (Win2K: 32 px) | `xfconf-query -c xfce4-desktop -p /desktop-icons/icon-size -s 32` | 32 |
| Taskbar buttons / Start button (Win2K: 16 px) | xfce4-panel `icon-size` (panel-1) | 16 |
| Notification area (Win2K: 16 px) | systray plugin `icon-size` = 16, `square-icons` = false | 16 |
| Thunar "Large Icons" (Win2K: 32 px) | `xfconf-query -c thunar -p /last-icon-view-zoom-level -s THUNAR_ZOOM_LEVEL_50_PERCENT` | 32 |
| Thunar Details/List (Win2K: 16 px) | `/last-details-view-zoom-level` = `THUNAR_ZOOM_LEVEL_25_PERCENT` | 16 |

The 22/24 px sizes are the native 16 px art centred on a transparent canvas, the same way Windows draws 16 px
tray icons in a taller taskbar. This keeps them crisp if the panel asks for 22 or 24.

## 6. Desktop launchers and things a theme cannot reach

* `/usr/share/paneless/desktop/Recycle Bin.desktop` uses `Icon=user-trash-full`, so it always shows the full bin.
  Prefer xfdesktop's built-in Trash icon (`/desktop-icons/file-icons/show-trash=true`), which switches between
  `user-trash` and `user-trash-full` (both are Win2K now). Otherwise use `Icon=user-trash`.
* **Firefox (snap)** has an absolute icon path that no theme can override. Install the shadow launcher
  `icons/integration/firefox_firefox.desktop` to `/usr/share/applications/firefox_firefox.desktop`. It has the same
  desktop-file ID, and `/usr/share` comes before `/var/lib/snapd/desktop` in `XDG_DATA_DIRS`, so it wins. It uses
  `Icon=web-browser`, which is IE5 in this theme. Then run `update-desktop-database /usr/share/applications`. The same
  approach works for the firmware-updater snap if it is visible.
* `hplj1020.desktop`, `python3.14.desktop` and `io.snapcraft.SessionAgent.desktop` use absolute icon paths. They are
  hidden or rarely seen. Leave them, or override them the same way.

## 7. Verify (optional)

```sh
python3 - <<'PY'
import gi; gi.require_version('Gtk','3.0'); from gi.repository import Gtk
t=Gtk.IconTheme(); t.set_custom_theme('Win2K')
for n in ('computer','user-home','user-trash-full','network-workgroup','start-here','system-run',
          'org.xfce.terminal','audio-volume-high-symbolic','nm-signal-75','dialog-warning'):
    i=t.lookup_icon_for_scale(n,32,2,0); print(n,'->',i and i.get_filename())
PY
```

Every name above should resolve under `/usr/share/icons/Win2K/`.

## Rebuilding / changing the mapping

Edit `icons/tools/mapping.tsv` (one Windows 2000 icon per line, followed by its icon names), then run:

```sh
<venv-with-Pillow>/bin/python -I icons/tools/build_theme.py icons/sources/icons_win2k_sp4_en icons/theme/Win2K
python3 -I icons/tools/audit.py icons/audit/iso-hicolor-listing.txt /usr/share/icons/Idk2k icons/theme/Win2K   # coverage
python -I icons/tools/preview.py icons/theme/Win2K icons/preview.png
```

Delete `icons/theme/Win2K` before rebuilding, so that names removed from the mapping disappear. Then repeat steps 1 and 3.
