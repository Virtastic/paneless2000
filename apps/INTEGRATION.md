# apps/ integration: Control Panel + Notepad

Everything that goes into the image is in `apps/rootfs/` (it mirrors absolute paths). `tools/`, `icon-sources/`,
`refs/` and `screenshots/` are build-time/QA only.

## What it ships

| Path | Purpose |
|---|---|
| `/usr/share/paneless/Control Panel/*.desktop` | 22 Win2K applets, exact names, A-Z (same set as the real Control Panel, 22 object(s)) |
| `/usr/share/paneless/Control Panel/.allsettings.desktop` | Xfce Settings Manager, hidden (dot file; Ctrl+H in Thunar) |
| `/usr/share/paneless/Control Panel/.paneless-folder.json` | machine-readable folder description for the `explorer/` replacement: title, web-view pane text (title, description, hint, links), view, sort, status-bar format, items with name/description/icon/exec |
| `/usr/share/paneless/Administrative Tools/*` (+ `.paneless-folder.json`) | Computer Management, Event Viewer, Performance, Services |
| `/usr/local/bin/paneless-control-panel [dir]` | opens the folder: `paneless-explorer` if installed (or `explorer=` in `/etc/paneless/cpl-tools.conf`), else Thunar; trusts the launchers first |
| `/usr/local/bin/paneless-trust-launchers [dir...]` | sets `metadata::xfce-exe-checksum` (per user, gvfs metadata) so Thunar shows Name=/Icon= and runs them without the "untrusted launcher" prompt |
| `/usr/local/bin/paneless-cpl` | Win2K dialogs: `system` (System Properties, 5 tabs), `mouse` (Buttons/Pointers/Motion/Hardware, native, xfconf-backed), `keyboard` (Speed/Input Locales/Hardware, native), `display` (Background and Settings native; Screen Saver and Appearance host the Xfce dialogs), `sounds`, `joy`, `telephon`, `schedtasks`, `sheet` (Win2K property sheet that XEmbeds an Xfce settings dialog), and fallback `devmgr`/`eventvwr`/`services` viewers. `devmgr`, `eventvwr`, `services`, `compmgmt` exec the `admintools/` commands (`devmgmt`, `eventvwr`, `services`, `compmgmt`) when present; override per tool with `devmgr=<cmd>` etc. in `/etc/paneless/cpl-tools.conf` |
| `/usr/share/paneless/system-properties/system-logo{,@2}.png` | System Properties monitor logo, native 1x and 2x |
| `/usr/share/icons/Win2K/{16,22,24,32,48}x*{,@2}/apps/paneless-*.png` | 20 extra original SP4 icons (sysdm, hdwwiz, folder options, inetcpl, scanners, scheduled tasks, printers, sounds, eventvwr, services, devmgr, perfmon, user profiles, hw profiles, net id, and main.cpl's mouse/keyboard dialog icons) |
| `/usr/local/bin/paneless-notepad` (+ `notepad` symlink) | **Notepad** (Python GTK3): exact menus File/Edit/Format/Help, "setuplog - Notepad" titles (extension hidden), white sunken edit area, both scroll bars, single-level toggling Undo, Find/Replace/Go To, Time/Date, Word Wrap, Font..., Page Setup/Print, CRLF kept. The startmenu already launches `paneless-notepad` |
| `/usr/share/fonts/truetype/paneless-console/` | "PANELESS Console": DejaVu Sans Mono glyphs with Lucida Console's vertical metrics (13 px lines at 10 pt, like Win2K); renamed per the Vera/DejaVu licence (LICENSE included) |
| `/usr/local/share/applications/org.xfce.mousepad.desktop` | "Notepad" -> `paneless-notepad %f` (same desktop-file id, so the text/plain default follows) |
| `/usr/local/share/applications/xfce-settings-manager.desktop` | "Control Panel" -> `paneless-control-panel` (Start menu `control` entry resolves through this file) |
| `/usr/share/gtksourceview-4/styles/win2k.xml` | (mousepad fallback) Notepad colours (white, black, navy selection, no highlighting) |
| `/usr/share/glib-2.0/schemas/91_paneless_apps.gschema.override` | Mousepad defaults: win2k scheme, Lucida Console substitute 10, no wrap/line numbers/status bar/toolbar, menubar on, SSD, no session restore |
| `/usr/share/themes/PANELESS/gtk-3.0/apps/mousepad.css` | Notepad edit area: Win2K sunken 2px client edge, white |
| `/etc/fonts/conf.d/60-paneless-notepad.conf` | "Lucida Console" -> PANELESS Console, then DejaVu Sans Mono |
| `/usr/local/sbin/paneless-notepad-patch` | (mousepad fallback, for anything that still runs `mousepad`) binary patch of libmousepad 0.7.0: title "Untitled - Notepad" / "x - Notepad", no "*", both scrollbars always shown |
| `/etc/apt/apt.conf.d/99paneless-notepad` | re-applies the patch after any dpkg run (no-op if the library changed) |

## build.sh (stage the folder)

```sh
rsync -a --exclude screenshots --exclude tools --exclude refs --exclude icon-sources "$HERE/apps/" "$STAGE/apps/"
```

## chroot-setup.sh

After `cp -a "$S/rootfs/." /` and after the `branding/` copy (branding ships older copies of the two
`/usr/local/share/applications` files above, marked "owner: apps"; apps must win), and before the
`gtk-3.0 -> gtk-4.0` theme copy:

```sh
log "Control Panel + Notepad (apps/)"
cp -a "$S/apps/rootfs/." /
chmod 755 /usr/local/bin/paneless-cpl /usr/local/bin/paneless-control-panel /usr/local/bin/paneless-trust-launchers \
          /usr/local/bin/paneless-notepad \
          /usr/local/sbin/paneless-notepad-patch
chmod 755 "/usr/share/paneless/Control Panel/"*.desktop "/usr/share/paneless/Control Panel/".*.desktop \
          "/usr/share/paneless/Administrative Tools/"*.desktop
grep -q 'apps/mousepad.css' /usr/share/themes/PANELESS/gtk-3.0/gtk.css || \
  printf '\n@import url("apps/mousepad.css");\n' >> /usr/share/themes/PANELESS/gtk-3.0/gtk.css
gtk-update-icon-cache -f -t -q /usr/share/icons/Win2K
glib-compile-schemas /usr/share/glib-2.0/schemas
/usr/local/sbin/paneless-notepad-patch || true
fc-cache -f /usr/share/fonts/truetype/paneless-console >/dev/null 2>&1 || true
```

Dependencies are already in the image: python3-gi, gir1.2-gtk-3.0, libgtksourceview-4-0, thunar 4.20.7,
mousepad 0.7.0, gnome-system-tools, synaptic, system-config-printer, simple-scan, gnome-font-viewer,
gnome-language-selector, nm-connection-editor, update-manager, yelp; `pactl`/`paplay` come from
pulseaudio-utils (already installed by chroot-setup.sh).

## paneless-session-setup (per user)

```sh
tq /misc-window-title-style string THUNAR_WINDOW_TITLE_STYLE_FOLDER_NAME_WITHOUT_THUNAR_SUFFIX   # "Control Panel", not "Control Panel - Thunar"
paneless-trust-launchers >/dev/null 2>&1 || true   # optional: paneless-control-panel also does it on every start
```

Desktop / Start menu: anything that should open the Control Panel runs `paneless-control-panel`
(the startmenu's `control` entry picks it up from `xfce-settings-manager.desktop`; a desktop icon, if any, uses
`Exec=paneless-control-panel`). If the whisker menu is still in the panel:
`xfconf-query -c xfce4-panel -p /plugins/plugin-5/settings-command --create -t string -s paneless-control-panel`.

## For explorer/

Read `<folder>/.paneless-folder.json` (`schema: paneless-folder/1`). `webview.title/description/hint/links` is the
left pane; on selection show the item's `name` (bold) + `description`. `statusbar` = `"{count} object(s)"` with
`count` = number of `items` (hidden items excluded); `statusbar_selected` = the item's description. Links carry
`exec` (PANELESS tool) and `fallback_exec` (stock program). Item `exec` is the .desktop Exec line.

## Verification done

- `desktop-file-validate`: all 27 launchers + 2 overrides clean.
- `xmllint --relaxng` (gtksourceview styles.rng): win2k.xml valid; fontconfig file well-formed.
- `glib-compile-schemas --strict --dry-run` on the image's schemas + 90_paneless + 91_paneless_apps: OK.
- Ran with the image's real binaries (bwrap over the extracted squashfs, Xvfb, xfwm4 + PANELESS theme):
  Thunar shows "Control Panel" with all 22 applets, Win2K names and icons, A-Z; Mousepad shows
  "setuplog - Notepad" (paneless-notepad) with 13 px Lucida-metric lines; System Properties, Mouse, Keyboard,
  Display render natively; the patched mousepad shows "setuplog.txt - Notepad".
- Side-by-side with real Win2K: `screenshots/compare-*.png` (sources in `refs/SOURCES.md`).

## Known gaps vs real Win2K (see screenshots/compare-*.png)

1. Control Panel window in the Thunar fallback: Thunar toolbar, address bar shows `/usr/share/paneless/Control Panel/`,
   folder icon in the caption, no web-view pane, status bar "24 files: ..." instead of "22 object(s)". The applets,
   names, icons and order match. `explorer/` renders the real window from `.paneless-folder.json`.
2. Accessibility Options, Power Options, and Display > Screen Saver / Appearance still host the Xfce dialogs inside
   a Win2K property-sheet frame (content is Xfce). Display has no Web / Effects tabs.
3. Date/Time, Regional Options, Users and Passwords, Network and Dial-up Connections, Printers, Add/Remove Programs,
   Fonts, Scanners and Cameras open the stock Xubuntu programs (not reskinned here).
4. Property sheets have no "?" caption button (window-manager decoration).
5. Mouse > Buttons uses the 64 px mouse icon instead of the Win2K bitmap; the double-click test area toggles a folder
   instead of the jack-in-the-box.
