# filedlg: integration

Windows 2000 Open / Save As / Browse for Folder / Print / Page Setup for GTK3 (module), GTK4 and
sandboxed apps (xdg-desktop-portal backend), Win2K tooltips and tray balloons. Design and rationale are
in `DESIGN.md`, refs in `refs/SOURCES.md`, side-by-sides in `screenshots/compare-*.png`.

Depends on the merged **explorer** workstream: the dialogs import `shellns`, `model`, `views` and `w2kdraw`
from `/usr/lib/ment2k-explorer` (override with `MENT2K_EXPLORER_LIB`). Printer icons are copies of cpl2's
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
chmod 755 /usr/local/lib/ment2k/filedlg/ment2k-filedlg /usr/local/lib/ment2k/filedlg/ment2k-portal \
          /usr/local/lib/ment2k/filedlg/ment2k-balloon
if command -v gcc >/dev/null; then
  gcc -shared -fPIC -O2 -Wall -o /usr/local/lib/ment2k/filedlg/libment2k-filedlg.so \
      /usr/local/lib/ment2k/filedlg/ment2k-filedlg-module.c || true   # a prebuilt .so is shipped anyway
fi
# tooltips: imported last, after theme-fixes' ment2k-fixes.css
for v in gtk-3.0 gtk-4.0; do
  G=/usr/share/themes/MENT2K/$v/gtk.css
  grep -q 'ment2k-tooltips.css' "$G" || printf '\n/* MENT2K filedlg: Win2K tooltips, must stay last */\n@import url("ment2k-tooltips.css");\n' >> "$G"
done
# balloons: ment2k-balloon owns org.freedesktop.Notifications; xfce4-notifyd stays installed as fallback
dpkg-divert --local --rename --divert /etc/xdg/autostart/xfce4-notifyd.desktop.ment2k-off \
  --add /etc/xdg/autostart/xfce4-notifyd.desktop
dpkg-divert --local --rename \
  --divert /usr/share/dbus-1/services/org.xfce.xfce4-notifyd.Notifications.service.ment2k-off \
  --add /usr/share/dbus-1/services/org.xfce.xfce4-notifyd.Notifications.service
systemctl --global mask xfce4-notifyd.service    # its autostart tries `systemctl --user start` first
```

### Combined module value (no overwrite anywhere)
The Xsession.d snippets are sourced in order and each one only appends:

```
62ment2k-branding  -> GTK3_MODULES=/usr/local/lib/ment2k/branding/libment2k-about.so
63ment2k-msgbox    -> GTK3_MODULES=...:/usr/local/lib/ment2k/theme-fixes/libment2k-msgbox.so
64ment2k-filedlg   -> GTK3_MODULES=/usr/local/lib/ment2k/branding/libment2k-about.so:/usr/local/lib/ment2k/theme-fixes/libment2k-msgbox.so:/usr/local/lib/ment2k/filedlg/libment2k-filedlg.so
                      GDK_DEBUG=${GDK_DEBUG:+$GDK_DEBUG,}portals
```

Nothing touches `GTK_MODULES` or the xsettings `Gtk/Modules`. Note: if the xsettings daemon ever publishes
`Gtk/Modules`, GTK *adds* those to `GTK3_MODULES`, it does not replace them.

## 3. What rootfs/ installs

| Path | What |
|---|---|
| `usr/local/lib/ment2k/filedlg/ment2k-filedlg` | helper: shows one dialog, prints the answer (also usable from scripts, see its header) |
| `usr/local/lib/ment2k/filedlg/ment2k_filedlg/` | `opensave.py` (Open/Save As), `browse.py` (Browse for Folder), `printdlg.py` (Print, Print to File, Page Setup), `w2k.py` (drawn controls), `request.py` |
| `usr/local/lib/ment2k/filedlg/res/` | comdlg toolbar bitmaps, History and Add Printer icons (cropped from the real refs), printer icons |
| `usr/local/lib/ment2k/filedlg/libment2k-filedlg.so` + `ment2k-filedlg-module.c` | GTK3 module (prebuilt with the Ubuntu 26.04 gcc; needs GLIBC 2.38+) |
| `etc/X11/Xsession.d/64ment2k-filedlg` | appends the module to GTK3_MODULES, `portals` to GDK_DEBUG |
| `usr/local/lib/ment2k/filedlg/ment2k-portal` | xdg-desktop-portal backend: FileChooser + Print (CUPS `lp`) |
| `usr/share/xdg-desktop-portal/portals/ment2k.portal` | backend registration (must be in /usr/share: xdg-desktop-portal only reads its DATADIR) |
| `usr/local/share/dbus-1/services/org.freedesktop.impl.portal.desktop.ment2k.service` | D-Bus activation of ment2k-portal |
| `etc/xdg/xdg-desktop-portal/xfce-portals.conf` | Ubuntu's xfce-portals.conf + `FileChooser=ment2k;gtk;` / `Print=ment2k;gtk;` (found via XDG_CONFIG_DIRS=/etc/xdg/xdg-xubuntu:/etc/xdg, before /usr/share) |
| `usr/share/themes/MENT2K/gtk-{3,4}.0/ment2k-tooltips.css` | Win2K tooltips (needs the `@import` above) |
| `usr/local/lib/ment2k/filedlg/ment2k-balloon` | org.freedesktop.Notifications daemon drawing Win2K tray balloons |
| `usr/local/share/dbus-1/services/org.freedesktop.Notifications.service`, `etc/xdg/autostart/ment2k-balloon.desktop` | balloon activation / autostart (XFCE only) |

## 4. For the main session

- **Firefox:** the image's Firefox is a snap, so it already uses the portal (= Win2K dialogs) with no pref.
  If logon-browser ever ships a deb Firefox, add to its autoconfig:
  `pref("widget.use-xdg-desktop-portal.file-picker", 1);`. Firefox's own print preview stays; its
  "Print using the system dialog" goes through GTK (module) or the portal.
- **LibreOffice:** with `libreoffice-gtk3` (installed) LO uses GtkFileChooserDialog -> the module covers it.
  LO's own Tools > Options > "Use LibreOffice dialogs" must stay off (default).
- **Opt-outs:** `MENT2K_REAL_FILECHOOSER=1` (GTK3 module, per app/session); remove `FileChooser=ment2k;` from
  the portals.conf for portals; balloons: `touch ~/.config/ment2k/balloon-off`.
- **Non-English locales:** the module selects GTK's file printer by its English name "Print to File";
  set `MENT2K_PRINT_TO_FILE_PRINTER` to the translated name if the image ever ships another UI language.
- Balloon fallback (xfce4-notifyd) theming if used: xfconf `xfce4-notifyd` `/theme=MENT2K`,
  `/notify-location=3`, `/initial-opacity=1.0`, `/do-fadeout=false`.

## 5. Testing (how the compares were made)

`tools/run.sh` starts Xvfb with `-displayfd`, marco and the MENT2K theme inside a bwrap of the Ubuntu
26.04 rootfs with `dbus-run-session`; `tools/dlg.sh` launches the helper; `tools/compare.sh` builds the
side-by-sides. Tooltip/balloon test scripts are in `tools/fork/`.
