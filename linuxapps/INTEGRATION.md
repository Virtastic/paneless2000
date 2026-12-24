# linuxapps: stock Linux programs that look like Windows 2000 programs

## Merge
1. `patch -p1 < linuxapps/patches/01-chroot-setup-linuxapps.patch`: copies `linuxapps/rootfs`, rebuilds the two small modules with the image's gcc (prebuilt copies are shipped), compiles the GSettings override.
2. `patch -p1 < linuxapps/patches/02-chroot-setup-wma-wmv.patch`: adds `gstreamer1.0-plugins-ugly` (192 KB plus four small libraries). Without it **nothing in the image can play .wma or .wmv**.
3. `patch -p1 < linuxapps/patches/03-build-stage-linuxapps.patch`: `build.sh` stages the folder.

`tools/make-patches.py` regenerates the patches if `chroot-setup.sh` or `build.sh` has moved on. The block must stay after branding/ (it replaces two of its `.desktop` files) and before the final icon and theme steps.

## How it works
`/usr/local/bin/<program>` is a symlink to `/usr/local/lib/ment2k/linuxapps/launch`. That script starts the untouched `/usr/bin/<program>` with:
- replacement UI templates (GLib `G_RESOURCE_OVERLAYS`), so menus and toolbars change without patching the program
- a CSS file per program, loaded only in that program
- first-run settings, copied only when the user has none
- `libment2k-gtk3app.so` (GTK 3 module) or `libment2k-gtk4app.so` (GTK 4 preload: no headerbar, so marco draws the title bar)

No packaged file is changed, so apt updates keep working. If an update renames a template, the program shows its stock look for that part. `MENT2K_REAL_APPS=1 atril` runs the stock program.

## Decisions
| Program | Decision |
|---|---|
| Atril | Restyled. Stays "Document Viewer", default for PDF, PS, EPUB, DjVu, XPS, CBZ |
| GIMP | Restyled: light Win2K theme, separate Toolbox/Layers/image windows, small colour icons, no Welcome window, own splash. Menu name "The GIMP" |
| HexChat | Restyled by settings: mIRC colours, tabs on top, terminal font, Libera.Chat preselected instead of "Ubuntu Servers". Double-size text at 2x |
| Rhythmbox | Restyled: flat toolbar, volume button. Keeps its name |
| Transmission | Restyled: colour toolbar, sunken status bar, compact list. Keeps its name |
| simple-scan | Rebuilt window: title bar, menu bar, toolbar, status bar. Named "Document Scanner", hidden from Programs (Win2K had no such entry). Reached from Control Panel > Scanners and Cameras and Imaging > File > Acquire Image... |
| Ristretto | Becomes Imaging: name, icon, menus (File Edit View Page Zoom Help), toolbar order, white page, status bar |
| Engrampa | Restyled: large captioned buttons in WinZip's style. Named "Archive Manager" |
| Parole | Only for playlists and DVDs now; the Media Player replica plays the rest. Play-sign logo removed, solid control bar |
| Font viewer (libadwaita) | Replaced as default by the Win2K font viewer replica (`ment2k-cpl2 fontview`) |
| pavucontrol | Start > Entertainment > Volume Control now opens the Win2K mixer replica (`ment2k-tray --mixer`). `pavucontrol` still runs by name |
| Xfburn (blank disc), GtkTerm (HyperTerminal), Gigolo (Synchronize) | Left: they already have a menu bar, toolbar and marco title bar. GtkTerm and Gigolo still show their own names in the title |
| Onboard (On-Screen Keyboard), Utility Manager | Left: not opened in this round; Utility Manager belongs to shell3/ |
| Orca settings (Narrator), GNOME Disks | Left: libadwaita headerbars, rarely seen. Narrator has no replica; GNOME Disks is hidden and Disk Management replaces it |
| Sudoku, sgt-*, Mugshot, GParted, BleachBit, HardInfo, baobab, Xfburn, GNOME Disks, Catfish, Parole, Clipman, Dictionary, MenuLibre, Panel Profiles, snap-store, firmware-updater, AbiWord | Not in the Start menu: `tools/dump-startmenu.py` runs the menu's own code and lists none of them |

File types are in `/etc/xdg/xfce-mimeapps.list`. It is read before `/etc/xdg/mimeapps.list`; a choice the user makes in Open With still wins. Office, HTML, mail, .exe and package types are not listed there.

`/usr/share/icons/Win2K/*/actions` gains 59 toolbar icons. At 1x they are the files GTK already used. At 2x they are the same art with doubled pixels, instead of the redrawn, modern-looking large versions. This applies to every GTK program.

## Tools
`tools/run.sh` (harness), `tools/rebuild.sh` (modules), `tools/mk-ui.py` (templates), `tools/mk-icons.py`, `tools/build_l10n.py` (window titles, Exit, Recycle Bin), `tools/mk-splash.sh`, `tools/mime-check.py` (what a double-click opens, 110 names).

## Known gaps
- The en_US text catalogs work when the session language is en_US.UTF-8. With `LANG=C.UTF-8` (the image's `/etc/default/locale`) they have no effect, and neither do branding's. Check the live session.
- .mid files do not play: that needs `gstreamer1.0-plugins-bad` and a sound font (`timgm6mb-soundfont`, 5.6 MB). Not added.
- .chm, .hlp and .mht have no program; Open With appears. .wri opens in AbiWord.
- An audio CD opens Rhythmbox, not a CD Player replica.
- Atril's Fit Page, Fit Width and Find buttons are behind the toolbar arrow at the default window width.
- HexChat is GTK 2: at 2x its text and scroll bars double, but check boxes and spacing stay small.
- Real Imaging has two rows of small toolbar buttons and an annotation toolbar; Ristretto has one row and cannot annotate.
- GIMP 3.2 has more tools and options than any 2000 version, and its tool icons are its own.
- Parole and Rhythmbox keep their own menu names (Media, Playback; Control, Tools).
- After a GIMP version upgrade its Welcome window can appear once.

## Tested
Everything below ran only in the Xvfb + bwrap sandbox (`tools/run.sh`: Ubuntu 26.04 userland, MENT2K theme, marco). Nothing has run in a VM, on a built ISO or on a Pixelbook.

| Check | Result |
|---|---|
| Each program opened at scale 1 (1100x800) and scale 2 (2400x1600) | OK, `screenshots/compare-*.png` and `2x-*.png` |
| Scan from SANE's virtual test scanner, add a torrent, play a song, open a zip, Extract Here, the Extract folder dialog | OK at scale 1 |
| `mime-check.py`, `dump-startmenu.py` with this folder merged | Results match the Decisions table |
| Image formats in Imaging; aac opus wav avi mkv mov mp4 webm mp3 flac m4a ogg in GStreamer | OK |
| Patches: `--dry-run` alone, applied in sequence to copies, `bash -n` | OK |

Not tested: patch 02 (WMA/WMV was only seen to fail without it), the `chroot-setup.sh` block inside a real build, a real scanner, a real IRC server, a real torrent download, printing, discs, Preferences and About dialogs of each program, a second user account, upgrades through apt.
