# filedlg: integration

Windows 2000 Open / Save As / Browse for Folder / Print / Page Setup for GTK3 (module), GTK4 and
sandboxed apps (xdg-desktop-portal backend), Win2K tooltips and tray balloons. Design and rationale are
in `DESIGN.md`, refs in `refs/SOURCES.md`, side-by-sides in `screenshots/compare-*.png`.

Depends on the merged **explorer** workstream: the dialogs import `shellns`, `model`, `views` and `w2kdraw`
from `/usr/lib/paneless-explorer` (override with `PANELESS_EXPLORER_LIB`). Printer icons are copies of cpl2's
`printui-420-*` icons. New packages: none (python3-gi, python3-dbus, gir1.2-gtk-3.0, xdg-desktop-portal(-gtk),
cups-client `lp`/`lpstat` are already in the image; without CUPS the printer list is empty and Print to file
still works).

## 1. build.sh (staging, next to the other workstream rsync lines)

```sh
rsync -a --exclude screenshots --exclude tools --exclude refs "$HERE/filedlg/" "$STAGE/filedlg/"
```

## 2. chroot-setup.sh: AFTER theme-fixes' block (its gtk.css import must come first) and after explorer's

```sh
log "filedlg: Win2K common dialogs (module + portal), tooltips, balloons"
cp -a "$S/filedlg/rootfs/." /
chmod 755 /usr/local/lib/paneless/filedlg/paneless-filedlg /usr/local/lib/paneless/filedlg/paneless-portal \
          /usr/local/lib/paneless/filedlg/paneless-balloon
if command -v gcc >/dev/null; then
  gcc -shared -fPIC -O2 -Wall -o /usr/local/lib/paneless/filedlg/libpaneless-filedlg.so \
      /usr/local/lib/paneless/filedlg/paneless-filedlg-module.c || true   # a prebuilt .so is shipped anyway
fi
# tooltips: imported last, after theme-fixes' paneless-fixes.css
for v in gtk-3.0 gtk-4.0; do
  G=/usr/share/themes/PANELESS/$v/gtk.css
  grep -q 'paneless-tooltips.css' "$G" || printf '\n/* PANELESS filedlg: Win2K tooltips, must stay last */\n@import url("paneless-tooltips.css");\n' >> "$G"
done
# balloons: paneless-balloon owns org.freedesktop.Notifications; xfce4-notifyd stays installed as fallback
dpkg-divert --local --rename --divert /etc/xdg/autostart/xfce4-notifyd.desktop.paneless-off \
  --add /etc/xdg/autostart/xfce4-notifyd.desktop
dpkg-divert --local --rename \
  --divert /usr/share/dbus-1/services/org.xfce.xfce4-notifyd.Notifications.service.paneless-off \
  --add /usr/share/dbus-1/services/org.xfce.xfce4-notifyd.Notifications.service
systemctl --global mask xfce4-notifyd.service    # its autostart tries `systemctl --user start` first
```

### Combined module value (no overwrite anywhere)
The Xsession.d snippets are sourced in order and each one only appends:

```
62paneless-branding  -> GTK3_MODULES=/usr/local/lib/paneless/branding/libpaneless-about.so
63paneless-msgbox    -> GTK3_MODULES=...:/usr/local/lib/paneless/theme-fixes/libpaneless-msgbox.so
64paneless-filedlg   -> GTK3_MODULES=/usr/local/lib/paneless/branding/libpaneless-about.so:/usr/local/lib/paneless/theme-fixes/libpaneless-msgbox.so:/usr/local/lib/paneless/filedlg/libpaneless-filedlg.so
                      GDK_DEBUG=${GDK_DEBUG:+$GDK_DEBUG,}portals
```

Nothing touches `GTK_MODULES` or the xsettings `Gtk/Modules`. Note: if the xsettings daemon ever publishes
`Gtk/Modules`, GTK *adds* those to `GTK3_MODULES`, it does not replace them.

## 3. What rootfs/ installs

| Path | What |
|---|---|
| `usr/local/lib/paneless/filedlg/paneless-filedlg` | helper: shows one dialog, prints the answer (also usable from scripts, see its header) |
| `usr/local/lib/paneless/filedlg/paneless_filedlg/` | `opensave.py` (Open/Save As), `browse.py` (Browse for Folder), `printdlg.py` (Print, Print to File, Page Setup), `w2k.py` (drawn controls), `request.py` |
| `usr/local/lib/paneless/filedlg/res/` | comdlg toolbar bitmaps, History and Add Printer icons (cropped from the real refs), printer icons |
| `usr/local/lib/paneless/filedlg/libpaneless-filedlg.so` + `paneless-filedlg-module.c` | GTK3 module (prebuilt with the Ubuntu 26.04 gcc; needs GLIBC 2.38+) |
| `etc/X11/Xsession.d/64paneless-filedlg` | appends the module to GTK3_MODULES, `portals` to GDK_DEBUG |
| `usr/local/lib/paneless/filedlg/paneless-portal` | xdg-desktop-portal backend: FileChooser + Print (CUPS `lp`) |
| `usr/share/xdg-desktop-portal/portals/paneless.portal` | backend registration (must be in /usr/share: xdg-desktop-portal only reads its DATADIR) |
| `usr/local/share/dbus-1/services/org.freedesktop.impl.portal.desktop.paneless.service` | D-Bus activation of paneless-portal |
| `etc/xdg/xdg-desktop-portal/xfce-portals.conf` | Ubuntu's xfce-portals.conf + `FileChooser=paneless;gtk;` / `Print=paneless;gtk;` (found via XDG_CONFIG_DIRS=/etc/xdg/xdg-xubuntu:/etc/xdg, before /usr/share) |
| `usr/share/themes/PANELESS/gtk-{3,4}.0/paneless-tooltips.css` | Win2K tooltips (needs the `@import` above) |
| `usr/local/lib/paneless/filedlg/paneless-balloon` | org.freedesktop.Notifications daemon drawing Win2K tray balloons |
| `usr/local/share/dbus-1/services/org.freedesktop.Notifications.service`, `etc/xdg/autostart/paneless-balloon.desktop` | balloon activation / autostart (XFCE only) |

## 4. For the main session

- **Firefox:** the image's Firefox is a snap, so it already uses the portal (= Win2K dialogs) with no pref.
  If logon-browser ever ships a deb Firefox, add to its autoconfig:
  `pref("widget.use-xdg-desktop-portal.file-picker", 1);`. Firefox's own print preview stays; its
  "Print using the system dialog" goes through GTK (module) or the portal.
- **LibreOffice:** with `libreoffice-gtk3` (installed) LO uses GtkFileChooserDialog -> the module covers it.
  LO's own Tools > Options > "Use LibreOffice dialogs" must stay off (default).
- **Opt-outs:** `PANELESS_REAL_FILECHOOSER=1` (GTK3 module, per app/session); remove `FileChooser=paneless;` from
  the portals.conf for portals; balloons: `touch ~/.config/paneless/balloon-off`.
- **Non-English locales:** the module selects GTK's file printer by its English name "Print to File";
  set `PANELESS_PRINT_TO_FILE_PRINTER` to the translated name if the image ever ships another UI language.
- Balloon fallback (xfce4-notifyd) theming if used: xfconf `xfce4-notifyd` `/theme=PANELESS`,
  `/notify-location=3`, `/initial-opacity=1.0`, `/do-fadeout=false`.

## 5. Testing (how the compares were made)

`tools/run.sh` starts Xvfb with `-displayfd`, marco and the PANELESS theme inside a bwrap of the Ubuntu
26.04 rootfs with `dbus-run-session`; `tools/dlg.sh` launches the helper; `tools/compare.sh` builds the
side-by-sides. Tooltip/balloon test scripts are in `tools/fork/`.
