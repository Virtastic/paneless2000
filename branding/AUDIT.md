# Branding audit: visible Ubuntu / Xubuntu / Xfce strings (Xubuntu 26.04.1 image)

Source: the ISO's `minimal`, `minimal.standard` and `minimal.standard.live` squashfs layers
(extracted and grepped: .desktop files, en_GB message catalogs decompiled with msgunfmt for
exact msgids, binaries' strings, polkit actions, casper scripts, Xsession.d).
Everything here is presentation-only. Nothing touches `/etc/os-release`, `/etc/lsb-release`,
package names or real system paths.

Fix legend: **D** = .desktop override in `/usr/local/share/applications`. **L** = en_US message
catalog (`/usr/share/locale/en_US/LC_MESSAGES/*.mo`, built by `tools/build_l10n.py`, reviewable
`.po` in `l10n/`). **U** = per-user setup (`branding-user-setup`). **C** = chroot line. **M** = GTK3
About module. **owner** = the workstream that owns the real replacement; my file is a no-clobber
fallback.

## 1. Menu entries (.desktop Name/GenericName/Comment)
All 80 overrides drop every localized Name/Comment/Keywords line, so no locale or keyword brings
"Xfce" back. Full list with owners: `desktop-owners.txt`.

| Original | Comes from | Fix |
|---|---|---|
| Thunar File Manager / File Manager / Bulk Rename / Removable Drives and Media | thunar, thunar-volman | D: **Windows Explorer** (actions: My Documents / My Computer / Recycle Bin); the rest hidden |
| Thunar Preferences | `/usr/share/xubuntu/applications` (shadows /usr/share) | D: **Folder Options** (owner apps). Needs XDG_DATA_DIRS reorder, see below |
| About Xfce | xfce4-about | D: **About Windows**, Exec=winver, hidden. C: `/usr/bin/xfce4-about` diverted to winver |
| Settings Manager + all Xfce settings applets | xfce4-settings, xfce4-power-manager, xfce4-screensaver... | D: Control Panel, Display, Wallpaper, Appearance, Keyboard, Mouse, Accessibility Options, Power Options, Screen Saver, Date/Time, Users and Passwords, Regional Options, Printers, Fonts, Volume Control (owner apps). Xfce-only applets (WM, Tweaks, Workspaces, Session, Color, Notifications, MIME, Settings Editor, Panel Profiles, Clipman, Menu Editor) hidden |
| Panel | xfce4-panel | D: **Taskbar & Start Menu** (owner startmenu) |
| Mousepad | mousepad | D: **Notepad** (owner apps) |
| Xfce Terminal, Terminal Emulator, XTerm, UXTerm | xfce4-terminal, xterm | D: **Command Prompt**, the rest hidden (owner cmd) |
| Task Manager | xfce4-taskmanager | D: Task Manager, Win2K comment (owner security) |
| Ristretto Image Viewer / Parole Media Player / MATE Calculator / Mines / Onboard | various | D: **Imaging / Windows Media Player / Calculator / Minesweeper / On-Screen Keyboard** (owner accessories) |
| Catfish File Search | catfish | D: **Search for Files or Folders** (owner startmenu) |
| Software Updater / Software & Updates / Additional Drivers / Firmware Updater / App Center / Synaptic / GDebi | update-manager, software-properties, snaps | D: **Windows Update**, **Add/Remove Programs**; the rest hidden but still runnable |
| Advanced Network Configuration | network-manager-gnome | D: **Network and Dial-up Connections** (owner network) |
| Disks / GParted | gnome-disk-utility, gparted | D: **Disk Management** / hidden (owner admintools) |
| Mail Reader / Web Browser | exo helpers | D: **Outlook Express** / hidden (owner logon-browser) |
| Help (xfhelp4 -> /usr/share/xubuntu-docs) | xubuntu-default-settings | D: hidden (owner everyday: Windows Help) |
| Install RELEASE (installer launcher, menu + live desktop copy) | ubuntu-desktop-bootstrap snap, casper 25adduser | D + U: **Windows 2000 Setup**, Win2K setup icon. The installer window itself (Flutter snap) still says Ubuntu/Xubuntu: **gap** |
| Screenshot, Dictionary, Xfburn, Engrampa, TeXInfo, Vim, About Me, Disk Usage Analyzer, feh, SGT Puzzles | various | D: hidden (no Win2K equivalent), still runnable |
| GIMP, LibreOffice, HexChat, Transmission, Rhythmbox, Thunderbird, Firefox | third-party | left as installed third-party programs (Firefox/IE: logon-browser) |

**XDG_DATA_DIRS:** Xubuntu's session puts `/usr/share/xubuntu:/usr/share/xfce4` in front of
`/usr/local/share`, so its stubs would beat our overrides. `/etc/X11/Xsession.d/62paneless-branding`
moves `/usr/local/share` to the front (it only holds PANELESS files on this image).

## 2. Built-in UI strings (gettext)
| String | Where | Fix (L) |
|---|---|---|
| "File System" (computer:/// root item, tree pane root, side pane) | gvfsd-computer, thunar | **Local Disk (C:)** |
| "Computer", "Browse Network", "Network" | thunar side pane / Go menu | **My Computer**, **My Network Places** |
| "Trash", "Empty Trash", "Move to Trash", "trash can"... (69 strings) | thunar, xfdesktop, gvfs | **Recycle Bin**, **Empty Recycle Bin**, **Delete** |
| "Thunar", "File Manager" in dialogs, tooltips, polkit "Run Thunar as root" | thunar | **Windows Explorer** |
| "Windows Network", "Local Network" | gvfsd-network/smb-browse | **Microsoft Windows Network**, **Entire Network** |
| "Desktop Settings...", "Create Launcher...", "Create Folder..." | xfdesktop desktop menu | **Properties**, **New Shortcut...**, **New Folder** |
| "Panel", "Panel Preferences...", "Log Out", "Xfce Panel", "Applications Menu" | xfce4-panel right-click menu, dialogs | **Taskbar**, **Properties**, **Log Off**, **Start** |
| "Log Out" | xfce4-session, libxfce4ui | **Log Off** |
| "Settings Manager", "Xfce" everywhere | xfce4-settings, libxfce4ui, exo, garcon, notifyd, power manager, screensaver, whisker | **Control Panel**, **Windows** |
| "Software Updater", "Ubuntu Pro", "Livepatch", "To upgrade Ubuntu..." (polkit) | update-notifier, update-manager | **Windows Update**, **critical updates**, "To upgrade Windows..." |
| GTK file chooser "Other Locations", "Recent", "Trash" | gtk30 | **My Computer**, **History**, **Recycle Bin** |
| "Mousepad", "Catfish" inside those apps | mousepad, catfish | **Notepad**, **Search** |

en_US is used (not en) so a future language-pack-en "en" catalog can't shadow these. Only changed
msgids are in the catalogs, so all other text falls through to the original English. Verified with
glibc `gettext -d thunar "File System"` under `LANG=en_US.UTF-8`.

## 3. About dialogs
| Item | Fix |
|---|---|
| Every GtkAboutDialog (Thunar, Mousepad, Ristretto, Parole, panel + plugins, xfdesktop, Catfish...) | M: GTK3 module overrides GtkAboutDialog's "show" handler and runs `winver --gtk-about <program>`. Shell parts show **About Windows**, apps show **About Notepad** etc. with their icon (as Win2K's ShellAbout does). Falls back to the real dialog if winver can't start. `PANELESS_REAL_ABOUT=1` disables it. Tested under Xvfb with a real GtkAboutDialog |
| xfce4-about (Help > About Xfce) | divert + .desktop -> winver |
| Help > Contents (Thunar, Settings): libxfce4ui opens docs.xfce.org | **gap**: needs a URL hook (everyday's Windows Help or logon-browser's browser). Proposed: the browser wrapper maps `docs.xfce.org/help.php?package=X` to the matching Windows Help topic |

## 4. Desktop and Explorer presentation
| Item | Fix |
|---|---|
| xfdesktop default icons Home / File System / Trash / Removable | U: all off (Win2K desktop shows My Documents, My Computer, My Network Places, Recycle Bin: session setup's own icons) |
| Thunar window title "Folder - Thunar" | U: `misc-window-title-style = FOLDER_NAME_WITHOUT_THUNAR_SUFFIX` -> "My Documents" (Win2K titles are just the folder name, see refs) |
| Side pane "Home" (the profile root, not a Win2K place) | U: hidden via Thunar `/hidden-bookmarks`; GTK bookmarks **My Documents**, **My Pictures** added |
| Xubuntu default custom actions | U: renamed **Open Command Window Here** (Win2K PowerToy name), **Search...**, **Print**; added **Disk Properties** on Local Disk (C:) |
| `~/snap`, leftover Documents/Music/... | U: removed if empty and no longer XDG dirs, otherwise listed in `~/.hidden` |

## 5. Text console / login MOTD
| Item | Fix |
|---|---|
| /etc/issue "Ubuntu 26.04.1 LTS \n \l", /etc/issue.net | C: dpkg-divert (package updates go to /etc/issue.ubuntu), replaced with "Microsoft Windows 2000 [Version 5.00.2195]" |
| update-motd.d "Welcome to Ubuntu", docs links, ESM/Pro, release upgrade | `/etc/skel/.hushlogin` (new users and the live user): pam_motd and "Last login" stay silent. Scripts untouched (they are apt-managed conffiles) |

## 6. Hostname
| Item | Fix |
|---|---|
| Live session hostname "xubuntu" (casper derives it from the flavour) | Add `hostname=WIN2K-PRO` to the **live** kernel command line (casper reads `hostname=`). `/etc/casper.conf` is NOT used: it's baked into the initrd, which build.sh doesn't regenerate. Username stays `xubuntu` |
| Installed hostname | Chosen in the installer (snap, suggests `<user>-<model>`). **Gap**: can't preset it without patching the snap. winver shows the hostname in capitals, like a Win2K computer name |

## 7. Elsewhere (owned by others, for reference)
lightdm greeter / login (logon-browser), GRUB (grub), Plymouth (done), nm-applet tray (network),
notifications as balloon tips (parked), apport (already purged), Start menu (startmenu).
