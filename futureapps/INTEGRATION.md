# futureapps: programs installed later look like Windows 2000 by themselves

Everything is set before logon or at build time, so a program added by the Setup wizard, apt, Flatpak or as an AppImage gets the look at its
first start, with no new logon. Programs keep their own names and icons. No vendor file is edited.

## Merge
1. `patches/01..06` with `patch -p1` from the project root (each is clean alone and in sequence; `tools/mkpatches.sh` with `WORK=<scratch>` rebuilds
   them from the current tree and `tools/edits.py`).
   - 01 `startmenu`: programs not in the image's own list are always shown, under their own name, in Programs (pure games in Games).
   - 02 `fonts` paneless-hidpi: `Xft.antialias: -1` (1 made Qt 6 text smooth at 100 %).
   - 03 `filedlg`: GTK stock names as button text (Chromium sends "gtk-open") become Open, Save...
   - 04 `gtk4` CSS: black text on every caption button (was white on grey in Text Editor when the caption is GTK's own).
   - 05 `chroot-setup.sh`: one section before "cleanup" + the Start menu list after autoremove. 06 `build.sh`: stages `futureapps/rootfs`.
2. The section in 05 must stay after every theme, icon, font and Wine step: it removes 727 third-party icon names from Idk2k/Win2K, rebuilds the icon
   caches, and copies the finished GTK theme and font rules to `/var/lib/paneless/themes` for Flatpak.
3. New packages: qt5ct, qt6ct, qt5- and qt6-xdgdesktopportal-platformtheme (about 10 MB download, 31 MB installed).
4. If the GTK theme or `/etc/fonts` rules are changed on an installed system, run `/usr/local/lib/paneless/futureapps/flatpak-share` again.

## What is in rootfs
| File | Does |
|---|---|
| `etc/X11/Xsession.d/61paneless-futureapps` | loads the two modules, `QT_QPA_PLATFORMTHEME=qt5ct`, Flatpak folders in `XDG_DATA_DIRS` from the first logon |
| `usr/local/lib/paneless/futureapps/paneless-apps3.c`, `paneless-apps4.c` (+ prebuilt .so) | header bars of GTK 3 / GTK 4 programs become a marco title bar + a tool bar; `PANELESS_KEEP_CSD=1` turns it off for one program |
| `etc/xdg/qt5ct`, `qt6ct`, `usr/share/qt?ct/colors` | Win2K palette, Tahoma 8, Windows style, portal Open/Save dialogs |
| `etc/skel/.config/kdeglobals`, `usr/share/color-schemes/PANELESS.colors` | the same colours for KDE programs, also inside Flatpak |
| `var/lib/flatpak/overrides/global`, `etc/skel/.local/share/flatpak/overrides/global`, `etc/skel/.themes/PANELESS-apps` | Flatpak: read-only access to theme, font rules and kdeglobals, nothing else |
| `etc/skel/.config/obs-studio/user.ini`, `Code/User/settings.json`, `VSCodium/...` | first-run settings: OBS System theme; VS Code system title bar and light Win2K colours |
| `etc/X11/Xresources/paneless-futureapps`, `usr/local/share/tcltk/paneless` | Tk/Tkinter theme, colours, font, scale |
| `usr/share/glib-2.0/schemas/95_paneless-futureapps.gschema.override` | "prefer light" for programs that are dark by default |
| `usr/lib/python3/dist-packages/paneless_appicon.py` | own icons crisp at 16 and 32 px in the Start menu |
| `prune-icons`, `flatpak-share`, `stock-list` | build-time steps |

## Existing fault fixed here
Ubuntu's Qt libraries recommend `qt5-/qt6-gtk-platformtheme`. With it, every Qt program (VLC, KCalc...) dies at start on the 01:29 image:
`libpaneless-about.so: undefined symbol: g_module_make_resident`, because Qt loads GTK privately. `libpaneless-apps3.so`, loaded first, makes GTK visible to our modules.
The Setup wizard installs without recommended packages, so it hits `apt install` in a terminal most.

## Tested (all in the Xvfb harness: image layer of 01:29 + current linuxapps, combos, deskmenu, pkginstall; marco without compositing; no VM, no Pixelbook)
- 100 % and 200 %: Qt 5 styles example, VLC, FeatherPad (Qt 6), KCalc, gedit, gnome-text-editor, libadwaita demo, Start menu, Tk demo (its last border settings at 100 % only).
- 100 %: GNOME Disks, Meld, gtk3-demo, OBS 32.1, GTK 4 dialogs, Java; 200 %: GTK 4 message boxes. Qt 6 Open dialog through the portal.
- Chromium 159 of the build host (not Ubuntu's, not Chrome), no setup: system title bar, Win2K colours, Tahoma, both scales.
  The Open dialog with our module was seen at 200 %, before patch 03; the label fix was tested by calling the dialog directly.
- Flatpak with a small locally made runtime, not Flathub: GTK 3, libadwaita, Qt 5 at both scales (100 % before the theme link was renamed to PANELESS-apps, 200 % after).
- No new logon: the installer's own AppImage function and Start menu notice were run with the menu already open once: the program appeared, own name and icon.
- linuxapps programs with the modules loaded: simple-scan, Rhythmbox, Transmission, Archive Manager, Atril, HexChat open normally.
- `prune-icons` on a copy: 4383 files removed, no dangling links. `stock-list`: about 230 ids. Flatpak's first start is the same with and without our overrides folder.

## Not tested
Real Chrome, Discord, Spotify, Steam, VS Code (settings from its source), Electron, SDL games, any snap, Flathub runtimes (KDE runtime with kdeglobals), a real .deb through pkexec,
the patched `chroot-setup.sh` and `build.sh` (syntax only), a real AppImage, the Pixelbook. The Discord, Chrome, Steam... entries in `compare-startmenu.png` are made-up launchers with placeholder icons.

## Limits
- Qt at 200 %: right size, but smooth text and 1-pixel bevels (Qt draws them; GTK is pixel-doubled).
- AppImages carry their own Qt: classic style from the environment, but Qt's own light grey #efefef and highlight blue. A program that chooses a dark theme stays dark.
- Flatpak GTK 4: caption drawn by our theme, program buttons stay in the caption (our module is not put into sandboxes on purpose). Flatpak Qt without the KDE runtime: Qt's own blue.
- Chromium/Electron: tabs, page area and menus keep their rounded shapes. Discord, Spotify, Steam and most Electron programs draw the whole window: only marco's title bar can be Win2K, some add their own strip below it.
- Snap: fonts come from the host, but themes only from theme snaps; gtk-common-themes has only its own. Ours would have to be a snap of its own, connected to each program by hand. Classic snaps (VS Code) are not confined and should follow the normal route.
- Java Swing stays in its Metal look. `-Dswing.defaultlaf=com.sun.java.swing.plaf.gtk.GTKLookAndFeel` gives our theme, but set for everything it makes Java programs without a display crash (tested), so it is not shipped.
- The seeded settings reach new user accounts only (the installer makes one).
