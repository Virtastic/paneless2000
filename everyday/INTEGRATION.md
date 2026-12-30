# everyday/ integration

Getting Started, Windows Help, Windows Update, tray Volume/Power Meter, Alt+Tab look,
Search key as Windows key, Win2K wallpapers + Sample.jpg. Everything is in `rootfs/`
(copy over `/`). Side-by-sides: `screenshots/compare-*.png`; references: `refs/`.

## 1. Files
| Path | What |
|---|---|
| usr/local/bin/paneless-welcome | "Getting Started with Windows 2000" (welcome.exe replica). `--startup` = autostart mode (exits if the user unticked "Show this screen at startup."; stored in `~/.config/paneless/welcome.conf`). Register Now → local help page, Discover Windows → help tour, Connect to the Internet → `paneless-connect-wizard` (network/, if present) else `nm-connection-editor` |
| usr/local/bin/paneless-help | Windows Help (hh.exe): Hide/Back/Forward/Options/Web Help, Contents/Index/Search/Favorites. WebKit2GTK 4.1 when installed, built-in renderer otherwise. `paneless-help [topic.htm] | --tour | --index WORD` |
| usr/share/paneless/help/ | contents.txt + topics/*.htm (Start Here, Getting Started, tour, Start menu, Explorer, Internet, Windows Update, games, Control Panel, display/wallpapers, keyboard, tray) + original hhctrl toolbar/tree bitmaps |
| usr/local/bin/paneless-windowsupdate | Windows Update (v4 site look): Welcome → Scan for updates → Pick updates to install (Critical Updates and Service Packs / Windows 2000 / Driver Updates, sizes, Add/Remove) → Review and install. PackageKit only (polkit asks for the password); fallback `pkcon` list + `update-manager` for install. `--updates` starts the scan |
| usr/local/bin/paneless-tray | Notification-area Volume + Power icons (original 16 px bitmaps, doubled crisp at 2x). Single click speaker = Volume popup, double click = Volume Control (sndvol32), right click menu. Double click power = Power Meter (+ battery details). Also `--volume-up/--volume-down/--mute-toggle` for the volume keys. **Volume never exceeds 100 %** |
| usr/local/bin/paneless-everyday-setup | per-user setup (xfconf/gsettings), see §4 |
| usr/share/applications/paneless-{welcome,help,windowsupdate,volume-control}.desktop | menu entries |
| etc/xdg/autostart/paneless-welcome.desktop, paneless-tray.desktop | autostart |
| usr/share/paneless/alttab/marco-alttab.css | Alt+Tab CoolSwitch CSS for marco's tab popup |
| usr/share/paneless/keyd/eve-search-tap.conf | optional keyd snippet (tap Search = Ctrl+Esc) |
| usr/share/backgrounds/win2k/ | the 23 original Win2K wallpapers (11 BMP tiles + 12 JPEG) |
| usr/share/paneless/samples/Sample.jpg | copied to My Pictures per user |

## 2. Packages (all in Ubuntu 26.04 "resolute", checked on Launchpad)
```
gir1.2-webkit2-4.1            # Help renders the topics with WebKit (main)
packagekit gir1.2-packagekitglib-1.0   # Windows Update backend (main)
gir1.2-upowerglib-1.0 upower  # Power Meter (main)
pulseaudio-utils              # pactl for the volume UI (main; works with PipeWire's pipewire-pulse)
wmctrl                        # Search+M minimize all
catfish                       # Search+F (universe; the Start menu's Search uses it too)
network-manager-gnome         # nm-connection-editor for "Connect to the Internet" (universe)
update-manager                # fallback installer only (main)
mate-polkit                   # polkit agent for the PackageKit password prompt, unless the
                              # session already autostarts one (xfce-polkit / policykit-1-gnome)
pavucontrol                   # optional: "Adjust Audio Properties" in the speaker menu (universe)
```
Build-time only (not in the image): cabextract + Pillow, to regenerate the assets.

## 3. chroot-setup.sh
```sh
apt-get install -y --no-install-recommends gir1.2-webkit2-4.1 packagekit gir1.2-packagekitglib-1.0 \
  gir1.2-upowerglib-1.0 upower pulseaudio-utils wmctrl catfish network-manager-gnome mate-polkit
chmod 755 /usr/local/bin/paneless-welcome /usr/local/bin/paneless-help /usr/local/bin/paneless-windowsupdate \
          /usr/local/bin/paneless-tray /usr/local/bin/paneless-everyday-setup
# Alt+Tab: append the CoolSwitch rules to the PANELESS GTK3 theme
cat /usr/share/paneless/alttab/marco-alttab.css >> /usr/share/themes/PANELESS/gtk-3.0/gtk.css
# Desktop settings: xfdesktop lists /usr/share/backgrounds; make the Win2K set a folder there
#   (already: /usr/share/backgrounds/win2k). Nothing else to do; the default stays the colour.
```
The Pixelbook keyd override is **optional** (see §5) and must stay EVE-gated.

## 4. paneless-session-setup (per user)
Add one line (after the startmenu/ shortcut block, before the panel restart):
```sh
/usr/local/bin/paneless-everyday-setup
```
It sets:
- `<Super>e` → `paneless-explore mycomputer`, `<Super>f` → `catfish`, `<Super>m` → `wmctrl -k on`,
  `<Super>F1` → `paneless-help`; marco `show-desktop` = `<Mod4>d` (Win+D).
  (Start menu on Search tap / Ctrl+Esc and `<Super>r` → `paneless-run` come from startmenu/.)
- marco Alt+Tab: `icon-size 32`, `alt-tab-max-columns 7`, `compositing-fast-alt-tab true`,
  `show-tab-border false`.
- `XF86AudioRaiseVolume/LowerVolume/Mute` → `paneless-tray --volume-up/--volume-down/--mute-toggle`
  (clamped at 100 %).
- copies Sample.jpg to `$(xdg-user-dir PICTURES)` (or `~/My Documents/My Pictures`).
- removes the panel `pulseaudio` and `power-manager-plugin` items from panel-1 (if present) and
  sets `xfce4-power-manager/show-tray-icon=false`; paneless-tray shows the Win2K icons instead.
  xfce4-power-manager keeps running (suspend, lid, low-battery actions): only its icon goes.
  Easier alternative: drop those two plugins from the PANELESS panel profile tarball and delete
  that block.

Defaults kept as Win2K: no wallpaper, solid #3A6EA5 (the existing session-setup wallpaper
block is untouched).

## 5. Search key = Windows key (Pixelbook)
keyd (pixelbook/, `/etc/keyd/cros.conf` from cros-pixel.conf) passes Search through as
`leftmeta`, so Super shortcuts work. Per pixelbook/INTEGRATION.md, Search+arrows,
Search+Backspace and Search+top-row are consumed by keyd; that's why nothing here binds
Super+arrows, and why `<Super>F1` only fires on keyboards with a real F1 key.

If the bare `Super_L` Start binding misfires (Start menu opening after Search+E), merge
`/usr/share/paneless/keyd/eve-search-tap.conf` into `[main]` of `/etc/keyd/cros.conf`
(`leftmeta = overload(meta, C-esc)`: tap sends Ctrl+Esc, which startmenu/ binds), in
pixelbook-setup's EVE-only branch, and remove the `Super_L`/`Super_R` bindings.

F1 on the desktop: Win2K opened Help; a global F1 binding would steal F1 from every app,
so it is not bound. Help is in Start > Help, Search+F1 (where F1 exists) and the Getting
Started window.

## 6. Start menu
startmenu/ already uses `paneless-help` for Help and `paneless-windowsupdate` for Windows
Update when present. Nothing to patch.

## 7. Wallpapers
Desktop settings (xfdesktop 4.20): Folder → "win2k" under /usr/share/backgrounds shows the
23 originals with their Win2K names. Tiles (*.bmp) need Style "Tiled", the JPEGs "Stretched"
or "Centered", as in Win2K. The default remains no picture + #3A6EA5.

## 8. Known deviations / notes
- No WM was available on the build host: the captures have no title bars. Titles are set:
  "Getting Started with Windows 2000", "Windows 2000" (help), "Windows Update", "Volume
  Control", "Power Meter".
- Help without WebKit uses the built-in renderer; the real Start Here page also has three
  photos and a connector line, which are not reproduced. With gir1.2-webkit2-4.1 installed
  the topic HTML/CSS renders natively.
- Windows Update follows the v4 site (2003-2006, what Win2K SP4 actually got) because no
  rendered v3 page survives; the header logo is the theme's update icon, not the MS flag
  logo.
- Alt+Tab: marco pads each icon 8+8 px, so the cell pitch is 64 px (Win2K: 48 px). No real
  Win2K Alt+Tab screenshot could be found; the mock (`tools/alttab_mock.py`) rebuilds
  marco's widget tree to test the CSS. Verify in the VM.
- Volume Control lines: Volume Control (default output), Wave (application streams),
  SW Synth (only while a MIDI synth plays), Line In (only if a line input exists).
- Power Meter: no real screenshot exists online for a battery machine; geometry is from the
  original dialog templates. Without a battery the power icon is hidden (as in Win2K).
- Gtk.StatusIcon (XEmbed) is used, which xfce4-panel 4.20's systray still supports.
- Testing: `tools/shot.py :98 <scale> out.png <window regex> <cmd>` (Xvfb + PANELESS theme);
  `PANELESS_WU_DEMO=1`, `PANELESS_TRAY_DEMO=1`, `PANELESS_HELP_NO_WEBKIT=1` for demo data.
