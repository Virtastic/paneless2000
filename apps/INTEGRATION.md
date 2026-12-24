# apps/ integration: Control Panel + Notepad

Everything that goes into the image is in `apps/rootfs/` (it mirrors absolute paths). `tools/`, `icon-sources/`,
`refs/` and `screenshots/` are build-time/QA only.

## What it ships

| Path | Purpose |
|---|---|
| `/usr/share/ment2k/Control Panel/*.desktop` | 22 Win2K applets, exact names, A-Z (same set as the real Control Panel, 22 object(s)) |
| `/usr/share/ment2k/Control Panel/.allsettings.desktop` | Xfce Settings Manager, hidden (dot file; Ctrl+H in Thunar) |
| `/usr/share/ment2k/Control Panel/.ment2k-folder.json` | machine-readable folder description for the `explorer/` replacement: title, web-view pane text (title, description, hint, links), view, sort, status-bar format, items with name/description/icon/exec |
| `/usr/share/ment2k/Administrative Tools/*` (+ `.ment2k-folder.json`) | Computer Management, Event Viewer, Performance, Services |
| `/usr/local/bin/ment2k-control-panel [dir]` | opens the folder: `ment2k-explorer` if installed (or `explorer=` in `/etc/ment2k/cpl-tools.conf`), else Thunar; trusts the launchers first |
| `/usr/local/bin/ment2k-trust-launchers [dir...]` | sets `metadata::xfce-exe-checksum` (per user, gvfs metadata) so Thunar shows Name=/Icon= and runs them without the "untrusted launcher" prompt |
| `/usr/local/bin/ment2k-cpl` | Win2K dialogs: `system` (System Properties, 5 tabs), `mouse` (Buttons/Pointers/Motion/Hardware, native, xfconf-backed), `keyboard` (Speed/Input Locales/Hardware, native), `display` (Background and Settings native; Screen Saver and Appearance host the Xfce dialogs), `sounds`, `joy`, `telephon`, `schedtasks`, `sheet` (Win2K property sheet that XEmbeds an Xfce settings dialog), and fallback `devmgr`/`eventvwr`/`services` viewers. `devmgr`, `eventvwr`, `services`, `compmgmt` exec the `admintools/` commands (`devmgmt`, `eventvwr`, `services`, `compmgmt`) when present; override per tool with `devmgr=<cmd>` etc. in `/etc/ment2k/cpl-tools.conf` |
| `/usr/share/ment2k/system-properties/system-logo{,@2}.png` | System Properties monitor logo, native 1x and 2x |
| `/usr/share/icons/Win2K/{16,22,24,32,48}x*{,@2}/apps/ment2k-*.png` | 20 extra original SP4 icons (sysdm, hdwwiz, folder options, inetcpl, scanners, scheduled tasks, printers, sounds, eventvwr, services, devmgr, perfmon, user profiles, hw profiles, net id, and main.cpl's mouse/keyboard dialog icons) |
| `/usr/local/bin/ment2k-notepad` (+ `notepad` symlink) | **Notepad** (Python GTK3): exact menus File/Edit/Format/Help, "setuplog - Notepad" titles (extension hidden), white sunken edit area, both scroll bars, single-level toggling Undo, Find/Replace/Go To, Time/Date, Word Wrap, Font..., Page Setup/Print, CRLF kept. The startmenu already launches `ment2k-notepad` |
| `/usr/share/fonts/truetype/ment2k-console/` | "MENT2K Console": DejaVu Sans Mono glyphs with Lucida Console's vertical metrics (13 px lines at 10 pt, like Win2K); renamed per the Vera/DejaVu licence (LICENSE included) |
| `/usr/local/share/applications/org.xfce.mousepad.desktop` | "Notepad" -> `ment2k-notepad %f` (same desktop-file id, so the text/plain default follows) |
| `/usr/local/share/applications/xfce-settings-manager.desktop` | "Control Panel" -> `ment2k-control-panel` (Start menu `control` entry resolves through this file) |
| `/usr/share/gtksourceview-4/styles/win2k.xml` | (mousepad fallback) Notepad colours (white, black, navy selection, no highlighting) |
| `/usr/share/glib-2.0/schemas/91_ment2k_apps.gschema.override` | Mousepad defaults: win2k scheme, Lucida Console substitute 10, no wrap/line numbers/status bar/toolbar, menubar on, SSD, no session restore |
| `/usr/share/themes/MENT2K/gtk-3.0/apps/mousepad.css` | Notepad edit area: Win2K sunken 2px client edge, white |
| `/etc/fonts/conf.d/60-ment2k-notepad.conf` | "Lucida Console" -> MENT2K Console, then DejaVu Sans Mono |
| `/usr/local/sbin/ment2k-notepad-patch` | (mousepad fallback, for anything that still runs `mousepad`) binary patch of libmousepad 0.7.0: title "Untitled - Notepad" / "x - Notepad", no "*", both scrollbars always shown |
| `/etc/apt/apt.conf.d/99ment2k-notepad` | re-applies the patch after any dpkg run (no-op if the library changed) |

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
chmod 755 /usr/local/bin/ment2k-cpl /usr/local/bin/ment2k-control-panel /usr/local/bin/ment2k-trust-launchers \
          /usr/local/bin/ment2k-notepad \
          /usr/local/sbin/ment2k-notepad-patch
chmod 755 "/usr/share/ment2k/Control Panel/"*.desktop "/usr/share/ment2k/Control Panel/".*.desktop \
          "/usr/share/ment2k/Administrative Tools/"*.desktop
grep -q 'apps/mousepad.css' /usr/share/themes/MENT2K/gtk-3.0/gtk.css || \
  printf '\n@import url("apps/mousepad.css");\n' >> /usr/share/themes/MENT2K/gtk-3.0/gtk.css
gtk-update-icon-cache -f -t -q /usr/share/icons/Win2K
glib-compile-schemas /usr/share/glib-2.0/schemas
/usr/local/sbin/ment2k-notepad-patch || true
fc-cache -f /usr/share/fonts/truetype/ment2k-console >/dev/null 2>&1 || true
```

Dependencies are already in the image: python3-gi, gir1.2-gtk-3.0, libgtksourceview-4-0, thunar 4.20.7,
mousepad 0.7.0, gnome-system-tools, synaptic, system-config-printer, simple-scan, gnome-font-viewer,
gnome-language-selector, nm-connection-editor, update-manager, yelp; `pactl`/`paplay` come from
pulseaudio-utils (already installed by chroot-setup.sh).

## ment2k-session-setup (per user)

```sh
tq /misc-window-title-style string THUNAR_WINDOW_TITLE_STYLE_FOLDER_NAME_WITHOUT_THUNAR_SUFFIX   # "Control Panel", not "Control Panel - Thunar"
ment2k-trust-launchers >/dev/null 2>&1 || true   # optional: ment2k-control-panel also does it on every start
```

Desktop / Start menu: anything that should open the Control Panel runs `ment2k-control-panel`
(the startmenu's `control` entry picks it up from `xfce-settings-manager.desktop`; a desktop icon, if any, uses
`Exec=ment2k-control-panel`). If the whisker menu is still in the panel:
`xfconf-query -c xfce4-panel -p /plugins/plugin-5/settings-command --create -t string -s ment2k-control-panel`.

## For explorer/

Read `<folder>/.ment2k-folder.json` (`schema: ment2k-folder/1`). `webview.title/description/hint/links` is the
left pane; on selection show the item's `name` (bold) + `description`. `statusbar` = `"{count} object(s)"` with
`count` = number of `items` (hidden items excluded); `statusbar_selected` = the item's description. Links carry
`exec` (MENT2K tool) and `fallback_exec` (stock program). Item `exec` is the .desktop Exec line.

## Verification done

- `desktop-file-validate`: all 27 launchers + 2 overrides clean.
- `xmllint --relaxng` (gtksourceview styles.rng): win2k.xml valid; fontconfig file well-formed.
- `glib-compile-schemas --strict --dry-run` on the image's schemas + 90_ment2k + 91_ment2k_apps: OK.
- Ran with the image's real binaries (bwrap over the extracted squashfs, Xvfb, xfwm4 + MENT2K theme):
  Thunar shows "Control Panel" with all 22 applets, Win2K names and icons, A-Z; Mousepad shows
  "setuplog - Notepad" (ment2k-notepad) with 13 px Lucida-metric lines; System Properties, Mouse, Keyboard,
  Display render natively; the patched mousepad shows "setuplog.txt - Notepad".
- Side-by-side with real Win2K: `screenshots/compare-*.png` (sources in `refs/SOURCES.md`).

## Known gaps vs real Win2K (see screenshots/compare-*.png)

1. Control Panel window in the Thunar fallback: Thunar toolbar, address bar shows `/usr/share/ment2k/Control Panel/`,
   folder icon in the caption, no web-view pane, status bar "24 files: ..." instead of "22 object(s)". The applets,
   names, icons and order match. `explorer/` renders the real window from `.ment2k-folder.json`.
2. Accessibility Options, Power Options, and Display > Screen Saver / Appearance still host the Xfce dialogs inside
   a Win2K property-sheet frame (content is Xfce). Display has no Web / Effects tabs.
3. Date/Time, Regional Options, Users and Passwords, Network and Dial-up Connections, Printers, Add/Remove Programs,
   Fonts, Scanners and Cameras open the stock Xubuntu programs (not reskinned here).
4. Property sheets have no "?" caption button (window-manager decoration).
5. Mouse > Buttons uses the 64 px mouse icon instead of the Win2K bitmap; the double-click test area toggles a folder
   instead of the jack-in-the-box.
