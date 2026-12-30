# theme-fixes: integration

QA round-1 fixes: Win2K palette, menus, widgets, marco title bars, message boxes, baked xfconf
defaults (no stock-Xubuntu flash at first login), desktop icon order and grid, taskbar, Alt+Space
labels, screensaver/DPMS. Compare images are in `screenshots/`.

## 1. build.sh (staging, next to the other workstream rsync lines, ~line 90)

```sh
rsync -a --exclude screenshots --exclude tools "$HERE/theme-fixes/" "$STAGE/theme-fixes/"
```

## 2. chroot-setup.sh: directly AFTER the fonts block (after line 143, the `marco-vectorize-buttons.py` run)

```sh
log "theme-fixes: Win2K palette, menus, widgets, marco frames, message boxes, xfconf defaults"
cp -a "$S/theme-fixes/rootfs/." /
chmod 755 /usr/local/lib/paneless/theme-fixes/*.py /usr/local/lib/paneless/theme-fixes/desktop-icon-order
bash "$S/theme-fixes/apply.sh"
```

Needs: PANELESS theme and Redmond97 Millennium already installed (line ~38-41), and fonts'
`marco-vectorize-buttons.py` (line 139-143). `apply.sh` patches `metacity-theme-1.xml` and its `.orig`,
then re-runs the vectorizer, so this order gives patched and vectorized frames. Running it before
the fonts block works too. It is idempotent (marker files), so running it twice does no harm.

- `gtk-3.0/gtk.css` is only edited in place (5 `@define-color` seds) and gets one appended line,
  `@import url("paneless-fixes.css");`. The later appends at lines 259 (mousepad) and 282 (everyday
  alt-tab CSS) still work and are kept.
- The xsettings seds at lines 177-199 now run on our `xsettings.xml`. They set the same values, so
  they are harmless and could be removed.
- The `xfce4-session.xml` marco edit (lines 200-212) is unaffected. We don't ship that file.
- `libpaneless-msgbox.so` is prebuilt in `rootfs/` and rebuilt with gcc if gcc is present in the chroot.
- The marco `.mo` is prebuilt as well (msgfmt is only used if present). It goes to
  `/usr/share/locale/{en_US,en}/LC_MESSAGES/marco.mo`. No package ships marco.mo there.

## 3. What rootfs/ installs

| Path | What |
|---|---|
| `/etc/xdg/xdg-xubuntu/xfce4/xfconf/xfce-perchannel-xml/xsettings.xml` | PANELESS, Win2K icons, Chicago95 cursors 32, Tahoma 8, AA 1, hintfull, RGBA none, lcdnone, sounds, MenuImages/ButtonImages false |
| `.../xfce4-panel.xml` | Win2K taskbar as **panel-1**: 5 Start launcher, 9 Show Desktop, 14 IE, 17 Outlook Express, 3 tasklist, 4 expander, 1 systray, 12 clock `%-I:%M %p`. No pulseaudio/power plugins |
| `.../xfce4-desktop.xml` | #3A6EA5 + tiled Background.png on eDP-1/eDP1/Virtual-1/VGA-1/HDMI-*/DP-*, icon-size 32, no Home/Trash/Filesystem/Removable icons, single workspace |
| `.../thunar.xml`, `xfwm4.xml` | session-setup's Thunar values; xfwm4 fallback theme |
| `.../xfce4-screensaver.xml` | saver + lock off (item 12) |
| `.../xfce4-power-manager.xml` | Win2K "Portable/Laptop": monitor off 15 min on AC, 5 min on battery, no blanking |
| `/etc/skel/.config/xfce4/panel/launcher-{5,14,17}/` (+ same under `/etc/xdg/xdg-xubuntu/xfce4/panel/`) | Start, "Launch Internet Explorer Browser", "Launch Outlook Express" |
| `/etc/skel/Desktop/*.desktop`, `/usr/share/paneless/desktop/Internet Explorer.desktop` | the 5 Win2K desktop icons (IE is new) |
| `/etc/X11/Xsession.d/63paneless-msgbox` | appends `libpaneless-msgbox.so` to `GTK3_MODULES` (keeps branding's module) |
| `/usr/share/themes/PANELESS/gtk-3.0/paneless-fixes.css` | menus, buttons, progress, combo, spin, file chooser places bar, focus, desktop icons, taskbar |
| `/usr/local/lib/paneless/theme-fixes/` | apply.sh helpers, msgbox module, marco .po/.mo, `desktop-icon-order` |

## 4. rootfs/usr/local/bin/paneless-session-setup

**Must change:**
- **Delete line 91** (`xfce4-panel-profiles load "$SHARE/PANELESS.tar.bz2"`). It would replace the baked
  panel and undo the Quick Launch order and clock. Keep line 92 (`startmenu-panel-setup`): it detects
  plugin-5 as already converted, then still writes the Start CSS import, keybindings and runs the
  resident menu. Lines 93-96 are compatible. everyday edits `/panels/panel-1`, and we bake panel-1.
- **Add after line 88** (once the desktop icons are copied):
  ```sh
  ( /usr/local/lib/paneless/theme-fixes/desktop-icon-order >/dev/null 2>&1 & )
  ```
  This sets the Win2K order: My Documents, My Computer, My Network Places, Recycle Bin, Internet Explorer.

**Now redundant (baked into the system defaults; harmless, can be removed):** lines 24-30
(theme/icons/cursor/font/hinting), 32-35 (sound xsettings, Modules), 45 (screensaver lock), 48-55
(Thunar), 77-79 (desktop icon size/home/trash), 97-102 (clock format loop). The wallpaper loop (61-76)
is also covered for the common connector names. Keep it for unusual ones.

**Keep:** 36-38 (gsettings sounds), 39-44 (shortcuts), 58 (`paneless-hidpi --apply`, which depends on resolution),
82-88 (desktop icon copy + trust checksum), 92-96, 104-109.

## 5. Not doable without C patches (documented for later)
- **marco window menu (item 10):** the `.mo` gives Restore (was Unmaximize) and Size (was Resize).
  Several things need `src/core/window-menu.c` / `src/ui/menu.c` changes:
  - Win2K order (Restore, Move, Size, Minimize, Maximize, separator, Close)
  - Restore always shown and greyed when not maximized
  - bold Close with "Alt+F4"
  - removing "Always on Top" / "Roll Up"
  Workspace items are already hidden (num-workspaces=1).
- **Desktop icon pitch (item 6):** xfdesktop 4.20 clamps negative cell-spacing to 0. It makes cells square and
  spreads rows over the screen height. Pitch is 86 px on the Pixelbook (Win2K: 75) and 95 px at 800x600.
  The first column also sits 16 px right of Win2K's x=21. Fixing either needs an
  `xfdesktop-icon-view.c` patch (cell height = icon + label, no row distribution).
- **Desktop right-click menu (item 11):** xfdesktop builds the file-manager menu in C. Win2K's menu
  (Active Desktop, Arrange Icons, Line Up Icons, Refresh, Paste, Paste Shortcut, New, Properties) can't
  be built from xfconf. Only partial routes exist:
  - an `xfdesktop` en `.mo` could rename items ("Arrange Desktop Icons" to "Line Up Icons", "Desktop
    Settings..." to "Properties")
  - Thunar UCA actions only appear in Thunar and on desktop *icons*, not on the empty desktop
- **Taskbar right-click menu (item 11):** this is xfce4-panel's "Panel" menu, also built in C. Win2K's
  (Toolbars, Cascade, Tile, Minimize All Windows, Task Manager, Properties) needs a panel patch or a
  replacement menu plugin.
- **Quick Launch cell width:** xfce4-panel sizes launcher cells itself and ignores CSS margins. Icons
  sit at x 71/95/115 instead of 74/97/120 (at 1x).
- **File chooser 32 px places icons (item 9):** GtkPlacesSidebar rows are icon + label side by side.
  Win2K's stacked 32 px Places bar needs the filedlg/ portal dialog. That workstream owns Open/Save,
  and our CSS only greys GTK's sidebar.

## 6. Notes for other workstreams
- **startmenu/:** the Start label sits on Win2K's exact rows (580-593 at 800x600, 1x), so there is no vertical offset.
  In the Xvfb test the button showed no white/#404040 bevel (only 2 px #808080 right/bottom), and the
  flag was 2 px left of Win2K's. Check it in the VM.
- **Clock:** at 1x its text rows match Win2K exactly (584-591). QA's "1 px high" came from the 2x VM shot.
  Please re-check after this lands.
