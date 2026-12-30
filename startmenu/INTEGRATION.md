# startmenu/: integration into the image

## 1. Files: copy `startmenu/rootfs/*` over `/` (chroot)
| Path | Mode | What |
|---|---|---|
| /usr/local/bin/paneless-startmenu | 755 | resident Start menu + Run dialog (Python/GTK3) |
| /usr/local/bin/paneless-startmenu-toggle | 755 | fast D-Bus client (`--keyboard`, `--run`) |
| /usr/local/bin/paneless-run | 755 | Run... dialog (Win+R) |
| /usr/local/lib/paneless/startmenu-panel-setup | 755 | per-user panel + keybinding switch (see 3) |
| /etc/xdg/autostart/paneless-startmenu.desktop | 644 | starts the resident instance (XFCE) |
| /etc/paneless/startmenu.conf | 644 | documented defaults |
| /usr/share/applications/paneless-startmenu.desktop | 644 | "Start" launcher item (NoDisplay) |
| /usr/share/applications/paneless-run.desktop | 644 | Run... (NoDisplay) |
| /usr/share/paneless/startmenu/* | 644 | startmenu.css, panel-start-button.css, banner, arrows, start-flag, icons/ (all 1x + @2) |

Shut Down... runs `paneless-shutdown` from `sounds/` (already merged); falls back to
`xfce4-session-logout`.

## 2. Packages
- Required (already in Xubuntu 26.04): python3-gi, gir1.2-gtk-3.0, libglib2.0-bin
  (gdbus).
- Used if present (all on the ISO): update-manager, catfish, yelp,
  system-config-printer, nm-connection-editor, thunar, mousepad, mate-calc,
  xfce4-terminal, gucharmap, gigolo, ristretto, thunderbird.
- PANELESS replicas are picked up automatically when their commands are on PATH:
  - accessories/: paneless-calc, -charmap, -mspaint, -sol, -freecell, -winmine,
    -mplayer2, -sndrec32
  - apps/: paneless-control-panel, paneless-cpl
  - everyday/: paneless-help, paneless-windowsupdate
  - explorer/ and cmd/, if they ship them under these names: paneless-explorer,
    paneless-cmd, paneless-notepad, paneless-wordpad

  Other names go into `PREFER` in paneless-startmenu.
- Optional backends, each item is shown only when installed: kmag (Magnifier), orca
  (Narrator), gtkterm (HyperTerminal), deja-dup (Backup), bleachbit (Disk Cleanup),
  hardinfo (System Information). Without accessories/, Paint falls back to
  drawing/kolourpaint/GIMP and WordPad to abiword/LibreOffice Writer.

## 3. Panel, Start button, keybindings (per user)
In `rootfs/usr/local/bin/paneless-session-setup`, add this right after the
`xfce4-panel-profiles load "$SHARE/PANELESS.tar.bz2"` line:
```sh
/usr/local/lib/paneless/startmenu-panel-setup
```
It:
1. Turns the whiskermenu plugin (plugin-5 in the PANELESS profile) into a `launcher`
   with the same id and position. It sets `items=[paneless-startmenu.desktop]` and
   `show-label=true`, and copies the .desktop to
   `~/.config/xfce4/panel/launcher-5/`.
2. Writes `~/.config/paneless/panel-start-button.css` (the shipped CSS, retargeted
   to `#launcher-<id>`) and @imports it from `~/.config/gtk-3.0/gtk.css`. This gives
   the Win2K Start button: 55x22 raised bevel, authentic flag, bold "Start".
3. Sets xfconf `xfce4-keyboard-shortcuts`. These replace Xubuntu's
   whiskermenu/xfrun4 bindings:
   - `/commands/custom/Super_L`, `Super_R`, `<Primary>Escape` =
     `paneless-startmenu-toggle --keyboard`
   - `/commands/custom/<Super>r` = `paneless-run`
4. Starts the resident menu (if needed) and restarts the panel.

Alternative: bake the same change into PANELESS.tar.bz2 (plugin-5 → launcher plus a
`launcher-5/paneless-startmenu.desktop` dir) and keep only steps 2 and 3 in the setup.

Verify in the VM (there was no xfce4-panel on the build host):
- The Start button is 2px from the left edge and 22px tall.
- The menu's bottom edge sits exactly on the button's top edge. If not, adjust
  `button_y` (and `button_x`/`button_width`) in `/etc/paneless/startmenu.conf` and the
  margins in `panel-start-button.css`. The defaults assume Win2K's 28px taskbar;
  PANELESS's panel is 27px.
- The sunken overlay drawn while the menu is open covers the launcher button
  exactly.

## 4. Testing
- `paneless-startmenu --dump` prints the full menu tree (no GUI needed).
- On the host, run `<venv>/bin/python -I startmenu/tools/test_xvfb.py startmenu [1|2] :92`.
  - It needs Xvfb, xdotool, dbus-run-session and Pillow.
  - It builds the menu from the Xubuntu 26.04 .desktop files in
    `tools/fixtures/xubuntu-26.04-applications/` (Exec stubbed), puts the sibling
    workstreams' bin dirs on PATH, and drives the app through the shipped gdbus client.
  - It writes `screenshots/*-{1,2}x.png`: menu, Programs > Accessories, Accessibility
    cascade, Documents, Settings, Search, keyboard-opened, Run.
- `tools/make_compares.py startmenu` then writes `screenshots/compare-*.png`, with
  ours on the left, the real Win2K screenshot from `refs/` on the right, and a
  pixel-diff column. Sources are in `refs/SOURCES.md`.
- `tools/build_assets.py` regenerates all bitmaps from `refs/`.
