# Icon audit: PANELESS / Idk2k on Xubuntu 26.04.1 (XFCE 4.20)

Generated with `tools/audit.py`. The raw per-icon results are in `audit/before.tsv` and `audit/after.tsv`.

## What was audited

| Input | Count | Source |
|---|---|---|
| `Icon=` values in `.desktop` files | 142 distinct names (from 205 files) | `casper/minimal.squashfs` + `casper/minimal.standard.squashfs` from `xubuntu-26.04.1-desktop-amd64.iso`: `usr/share/applications/*`, `etc/xdg/autostart/*`, `usr/share/xfce4/panel/plugins/*`, plus our layer (`upper/usr/share/applications`, `upper/etc/xdg/autostart`, `upper/usr/share/paneless/desktop`). List: `audit/desktop-icons.tsv` |
| Standard freedesktop names used by GTK, Thunar, xfdesktop, xfce4-panel, the tray (nm-applet, pulseaudio, power manager) and dialogs | 323 distinct names | `audit/standard-names.txt` (places, devices, actions, apps/categories, mimetypes, status/tray, dialogs) |
| **Total** | **465 distinct names** | |

Firefox and Thunderbird are snaps in 26.04 (`snap:firefox` is in `minimal.standard.manifest`). The snap `.desktop` file is generated at first boot under `/var/lib/snapd/desktop/applications/` with an **absolute** `Icon=/snap/firefox/<rev>/default256.png`, so no icon theme can restyle it. `INTEGRATION.md` gives a workaround. The `thunderbird.desktop` deb shim uses `Icon=thunderbird`, which the theme can override.

Resolution model, as in GTK3: the configured theme, then its `Inherits` chain, then `hicolor`. The exact name is tried first, then the name without `-symbolic`, then the generic fallback (trailing `-part` stripped).

## Key findings

1. **The `Inherits` line in Idk2k is broken.** It reads `Inherits=hicolor #,WhiteSur,Tela-purple,Numix`. The icon-theme spec does not allow inline comments, so GTK reads four themes: `hicolor #`, `WhiteSur`, `Tela-purple` and `Numix`. None of them exist. GTK always appends `hicolor`, so the chain that actually applies is **Idk2k → hicolor**. There is no fallback to elementary-xfce, Adwaita or gnome: any name Idk2k lacks shows the application's own full-colour hicolor icon, or nothing. The xsettings value `Gtk/FallbackIconTheme=gnome` is not used by GTK3 icon lookup.
2. **Idk2k ships 1,154 zero-byte PNGs and 47 dangling symlinks.** Upstream MENT2K committed these as empty blobs (git blob `e69de29…`, for example `apps/32/preferences-desktop-keyboard.png`). They cover 236 distinct icon names. GTK counts an empty file as present, so it does **not** fall through to the next theme. The icon renders blank or as `image-missing` at that size. 32 of the audited names are affected: 9 are empty at every size and 23 at some sizes.
3. **Idk2k is Windows 98 SE art, not Windows 2000.** It covers most names, but the icons people notice most are the Win98 versions: My Computer, My Documents, Network Neighborhood, Recycle Bin, the Start-menu items, MS-DOS Prompt and the Control Panel applets. Its tray icons (volume, network, battery) are custom drawings, not Windows art. Idk2k includes `*_win2k.png` variants for only four names (computer at 22/24/64 px, network-workgroup, user-trash/-full at 22–32 px, multimedia-video-player). They are never activated, because `win2k_icons.awk` is not run.
4. No audited name resolves to a non-classic theme other than hicolor. The non-classic icons all come from hicolor app icons: Simon Tatham puzzles, Sudoku, Transmission, Hexchat, panel plugins and others.

## Coverage

"Classic" means the icon is drawn from Windows-era art, either the Win2K overlay or Idk2k (Win98). "Win2K-authentic" means it comes from an original Windows 2000 SP4 resource.

| Result (465 names) | Before: Idk2k only | After: Win2K → Idk2k → hicolor |
|---|---|---|
| **Win2K-authentic (overlay)** | 0 (0 %) | **275 (59.1 %)** |
| Idk2k icon, valid (Win98-style classic) | 371 (79.8 %) | 142 (30.5 %) |
| Idk2k icon, empty file at some or all sizes (broken) | 32 (6.9 %) | 2 (0.4 %) → 0 once the empty files are deleted (INTEGRATION.md step 2) |
| Falls through to hicolor (app's own modern icon) | 55 (11.8 %) | 41 (8.8 %) |
| Missing everywhere | 4 | 2 (`xfpm-battery-000`, `picom`) |
| Absolute path in `.desktop` (cannot be themed) | 3 | 3 |
| **Classic total (Win2K + valid Idk2k)** | **371 (79.8 %)** | **417 (89.7 %)**, or 419 (90.1 %) after deleting the empty files |

By group:

| Group | Before: valid classic | After: Win2K / Idk2k / other |
|---|---|---|
| Standard freedesktop names (323) | 302 Idk2k, 18 broken, 3 missing | 194 / 126 / 3 (2 partly broken, 1 missing) |
| `.desktop` `Icon=` names (142) | 69 Idk2k, 14 broken, 55 hicolor, 1 missing, 3 abspath | 81 / 16 / 45 (41 hicolor, 1 missing, 3 abspath) |

## Names that were missing, broken or non-classic before the overlay

### Empty in Idk2k at every size (broken)
| Icon name | Used by | Before (Idk2k) | After (Win2K overlay) |
|---|---|---|---|
| `preferences-desktop-keyboard` | std:apps | Idk2k!broken | Win2K |
| `application-x-desktop` | std:mimetypes | Idk2k!broken | Win2K |
| `nm-device-wired` | std:status | Idk2k!broken | Win2K |
| `nm-vpn-active-lock` | std:status | Idk2k!broken | Win2K |
| `blueman-device` | desktop:blueman-adapters.desktop | Idk2k!broken | Win2K |
| `engrampa` | desktop:engrampa.desktop | Idk2k!broken | Win2K |
| `org.gnome.Yelp` | desktop:org.gnome.Yelp.desktop | Idk2k!broken | Win2K |
| `org.xfce.gigolo` | desktop:gigolo.desktop | Idk2k!broken | Win2K |
| `org.xfce.panel.applicationsmenu` | desktop:applicationsmenu.desktop | Idk2k!broken | Win2K |

### Empty in Idk2k at some sizes (blank at those sizes)
| Icon name | Used by | Before (Idk2k) | After (Win2K overlay) |
|---|---|---|---|
| `folder-saved-search` | std:places | Idk2k!partial | Win2K |
| `drive-removable-media` | std:devices | Idk2k!partial | Win2K |
| `media-flash` | std:devices | Idk2k!partial | Win2K |
| `media-removable` | std:devices | Idk2k!partial | Win2K |
| `input-gaming` | std:devices | Idk2k!partial | Win2K |
| `network-wired` | std:devices | Idk2k!partial | Win2K |
| `edit-find` | std:actions | Idk2k!partial | Win2K |
| `preferences-desktop-peripherals` | std:apps | Idk2k!partial | Win2K |
| `mail-client` | std:apps | Idk2k~fallback!partial | Win2K |
| `network-idle` | std:status | Idk2k!partial | Win2K |
| `nm-device-wireless` | std:status | Idk2k!partial | Win2K |
| `battery-level-100` | std:status | Idk2k!partial | Idk2k!partial |
| `battery-level-10` | std:status | Idk2k!partial | Idk2k!partial |
| `audio-volume-off` | std:status | Idk2k!partial | Win2K |
| `org.gnome.SimpleScan` | desktop:simple-scan.desktop | Idk2k!partial | Win2K |
| `org.xfce.about` | desktop:xfce4-about.desktop | Idk2k!partial | Win2K |
| `org.xfce.appfinder` | desktop:xfce4-appfinder.desktop | Idk2k!partial | Win2K |
| `org.xfce.mailreader` | desktop:xfce4-mail-reader.desktop | Idk2k!partial | Win2K |
| `org.xfce.panel.showdesktop` | desktop:showdesktop.desktop | Idk2k!partial | Win2K |
| `org.xfce.panel` | desktop:panel-preferences.desktop | Idk2k!partial | Win2K |
| `org.xfce.settings.keyboard` | desktop:xfce-keyboard-settings.desktop | Idk2k!partial | Win2K |
| `org.xfce.settings.mouse` | desktop:xfce-mouse-settings.desktop | Idk2k!partial | Win2K |
| `org.xfce.xfdesktop` | desktop:xfce-backdrop-settings.desktop | Idk2k!partial | Win2K |

### Missing everywhere
| Icon name | Used by | Before (Idk2k) | After (Win2K overlay) |
|---|---|---|---|
| `accessories-screenshot` | std:apps | MISSING | Win2K |
| `application-x-addon` | std:mimetypes | MISSING | Win2K |
| `xfpm-battery-000` | std:status | MISSING | MISSING |
| `picom` | desktop:picom.desktop | MISSING | MISSING |

### Fell through to hicolor (modern full-colour app icons)
| Icon name | Used by | Before (Idk2k) | After (Win2K overlay) |
|---|---|---|---|
| `io.github.Hexchat` | desktop:io.github.Hexchat.desktop | hicolor | Win2K |
| `livepatch` | desktop:software-properties-livepatch.desktop | hicolor | Win2K |
| `org.gnome.font-viewer` | desktop:org.gnome.font-viewer.desktop | hicolor | Win2K |
| `org.gnome.Sudoku` | desktop:org.gnome.Sudoku.desktop | hicolor | hicolor |
| `org.xfce.panel.cpugraph` | desktop:cpugraph.desktop | hicolor | Win2K |
| `org.xfce.panel.netload` | desktop:netload.desktop | hicolor | Win2K |
| `org.xfce.PanelProfiles` | desktop:org.xfce.PanelProfiles.desktop | hicolor | Win2K |
| `org.xfce.panel.systemload` | desktop:systemload.desktop | hicolor | Win2K |
| `org.xfce.panel.systray` | desktop:systray.desktop | hicolor | Win2K |
| `org.xfce.panel.weather` | desktop:weather.desktop | hicolor | hicolor |
| `org.xfce.panel.whiskermenu` | desktop:whiskermenu.desktop | hicolor | Win2K |
| `org.xfce.panel.xkb` | desktop:xkb.desktop | hicolor | Win2K |
| `sgt-blackbox` | desktop:sgt-blackbox.desktop | hicolor | hicolor |
| `sgt-bridges` | desktop:sgt-bridges.desktop | hicolor | hicolor |
| `sgt-cube` | desktop:sgt-cube.desktop | hicolor | hicolor |
| `sgt-dominosa` | desktop:sgt-dominosa.desktop | hicolor | hicolor |
| `sgt-fifteen` | desktop:sgt-fifteen.desktop | hicolor | hicolor |
| `sgt-filling` | desktop:sgt-filling.desktop | hicolor | hicolor |
| `sgt-flip` | desktop:sgt-flip.desktop | hicolor | hicolor |
| `sgt-flood` | desktop:sgt-flood.desktop | hicolor | hicolor |
| `sgt-galaxies` | desktop:sgt-galaxies.desktop | hicolor | hicolor |
| `sgt-guess` | desktop:sgt-guess.desktop | hicolor | hicolor |
| `sgt-inertia` | desktop:sgt-inertia.desktop | hicolor | hicolor |
| `sgt-keen` | desktop:sgt-keen.desktop | hicolor | hicolor |
| `sgt-launcher` | desktop:org.bluesabre.SgtLauncher.desktop | hicolor | Win2K |
| `sgt-lightup` | desktop:sgt-lightup.desktop | hicolor | hicolor |
| `sgt-loopy` | desktop:sgt-loopy.desktop | hicolor | hicolor |
| `sgt-magnets` | desktop:sgt-magnets.desktop | hicolor | hicolor |
| `sgt-map` | desktop:sgt-map.desktop | hicolor | hicolor |
| `sgt-mines` | desktop:sgt-mines.desktop | hicolor | Win2K |
| `sgt-mosaic` | desktop:sgt-mosaic.desktop | hicolor | hicolor |
| `sgt-netslide` | desktop:sgt-netslide.desktop | hicolor | hicolor |
| `sgt-net` | desktop:sgt-net.desktop | hicolor | hicolor |
| `sgt-palisade` | desktop:sgt-palisade.desktop | hicolor | hicolor |
| `sgt-pattern` | desktop:sgt-pattern.desktop | hicolor | hicolor |
| `sgt-pearl` | desktop:sgt-pearl.desktop | hicolor | hicolor |
| `sgt-pegs` | desktop:sgt-pegs.desktop | hicolor | Win2K |
| `sgt-range` | desktop:sgt-range.desktop | hicolor | hicolor |
| `sgt-rect` | desktop:sgt-rect.desktop | hicolor | hicolor |
| `sgt-samegame` | desktop:sgt-samegame.desktop | hicolor | hicolor |
| `sgt-signpost` | desktop:sgt-signpost.desktop | hicolor | hicolor |
| `sgt-singles` | desktop:sgt-singles.desktop | hicolor | hicolor |
| `sgt-sixteen` | desktop:sgt-sixteen.desktop | hicolor | hicolor |
| `sgt-slant` | desktop:sgt-slant.desktop | hicolor | hicolor |
| `sgt-solo` | desktop:sgt-solo.desktop | hicolor | Win2K |
| `sgt-tents` | desktop:sgt-tents.desktop | hicolor | hicolor |
| `sgt-towers` | desktop:sgt-towers.desktop | hicolor | hicolor |
| `sgt-tracks` | desktop:sgt-tracks.desktop | hicolor | hicolor |
| `sgt-twiddle` | desktop:sgt-twiddle.desktop | hicolor | hicolor |
| `sgt-undead` | desktop:sgt-undead.desktop | hicolor | hicolor |
| `sgt-unequal` | desktop:sgt-unequal.desktop | hicolor | hicolor |
| `sgt-unruly` | desktop:sgt-unruly.desktop | hicolor | hicolor |
| `sgt-untangle` | desktop:sgt-untangle.desktop | hicolor | hicolor |
| `transmission-gtk` | desktop:transmission-gtk.desktop | hicolor | hicolor |
| `xfce4-indicator-plugin` | desktop:indicator.desktop | hicolor | hicolor |

### Absolute icon paths (no theme can override)
| Icon name | Used by | Before (Idk2k) | After (Win2K overlay) |
|---|---|---|---|
| `/usr/share/pixmaps/hplj1020_icon.png` | desktop:hplj1020.desktop | abspath | abspath |
| `/usr/share/pixmaps/python3.14.xpm` | desktop:python3.14.desktop | abspath | abspath |
| `/usr/share/snapd/snapcraft-logo-bird.svg` | desktop:io.snapcraft.SessionAgent.desktop | abspath | abspath |

## Still served by Idk2k after the overlay (Win98-style; acceptable or no Win2K equivalent)

These names have no separate Windows 2000 *icon* resource. Examples: toolbar actions, which Win2K stored as bitmap strips in `browseui.dll` and `shell32.dll`; LibreOffice; weather; modern status concepts. Where an icon exists, the Win98 and Win2K versions are the same or nearly the same. Idk2k is kept for these.

Standard names: `folder-download` `folder-music` `folder-videos` `folder-templates` `folder-publicshare` `folder-new` `emblem-symbolic-link` `audio-headphones` `display-projector` `document-new` `document-open` `document-save` `document-save-as` `document-print` `document-print-preview` `document-properties` `document-revert` `document-send` `edit-copy` `edit-cut` `edit-paste` `edit-delete` `edit-undo` `edit-redo` `edit-find-replace` `edit-select-all` `edit-clear` `go-up` `go-down` `go-previous` `go-next` `go-home` `go-first` `go-last` `go-jump` `go-top` `go-bottom` `list-add` `list-remove` `view-refresh` `view-sort-ascending` `view-sort-descending` `view-list` `view-grid` `view-fullscreen` `view-restore` `zoom-in` `zoom-out` `zoom-original` `zoom-fit-best` `window-close` `window-new` `window-maximize` `window-minimize` `window-restore` `process-stop` `help-about` `format-text-bold` `format-text-italic` `format-text-underline` `mail-send` `mail-message-new` `mail-reply-sender` `mail-forward` `appointment-new` `contact-new` `bookmark-new` `address-book-new` `media-eject` `media-playback-start` `media-playback-pause` `media-playback-stop` `media-skip-forward` `media-skip-backward` `media-record` `object-rotate-left` `object-rotate-right` `tab-new` `accessories-dictionary` `office-calendar` `text-x-preview` `text-x-python` `text-x-csrc` `application-pdf` `application-x-cd-image` `image-svg+xml` `x-office-spreadsheet` `x-office-presentation` `x-office-drawing` `x-office-calendar` `x-office-address-book` `image-missing` `image-loading` `security-high` `security-medium` `security-low` `network-wireless-acquiring` `nm-stage01-connecting01` `battery-full` `battery-good` `battery-low` `battery-caution` `battery-empty` `battery-missing` `battery-level-100` `battery-level-50` `battery-level-10` `microphone-sensitivity-high` `microphone-sensitivity-muted` `bluetooth-disabled` `weather-clear` `weather-few-clouds` `weather-overcast` `weather-showers` `weather-snow` `weather-storm` `mail-unread` `mail-read` `printer-printing` `printer-error` `user-available` `user-offline` `task-due` `appointment-soon` `xfpm-battery-100` `xfpm-battery-060` `xfpm-battery-020` `indicator-messages`

`.desktop` names: `apport` `atril` `gimp` `libreoffice-calc` `libreoffice-draw` `libreoffice-impress` `libreoffice-math` `libreoffice-startcenter` `libreoffice-writer` `lightdm-gtk-greeter-settings` `org.xfce.Dictionary` `org.xfce.notification` `org.xfce.panel.pager` `org.xfce.panel.separator` `org.xfce.session` `org.xfce.workspaces`

Battery discharge levels (`battery-*`, `battery-level-*`, `xfpm-battery-*`) stay on Idk2k on purpose. The Windows 2000 SP4 icon dump has no battery-level tray icons (see SOURCES.md), and a fixed battery picture would hide the charge level on the Pixelbook.
