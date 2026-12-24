# Mapping: freedesktop/XFCE icon names → Windows 2000 Professional icons

The machine-readable source of truth is `tools/mapping.tsv`; `tools/build_theme.py` turns it into `theme/Win2K/`.
Every source is an original icon resource from a clean **Windows 2000 Professional SP4** install
(`file : group-icon resource ID`, as named by wrestool in the archive.org dump — see SOURCES.md).
Resource IDs are *not* the same as the "index" shown in Windows' Change Icon dialog
(e.g. Recycle Bin = shell32.dll resource 32/33 = index 31/32; My Computer = explorer.exe resource 100 = index 0).

113 Windows 2000 icons → 506 icon names (aliases are symlinks inside the theme).
`preview.png` shows every mapped icon at 32 px, 16 px, 16 px@2 (HiDPI), 48 px and 24 px (tray).

## Key Windows 2000 shell items

| Windows 2000 | Icon names it now provides |
|---|---|
| My Computer (`explorer.exe` 100) | `computer` |
| My Documents (`mydocs.dll` 100) | `user-home`, `folder-documents` (desktop "My Documents" launcher uses `folder-documents`) |
| My Network Places (`shell32.dll` 18) | `network-workgroup`, `network` |
| Recycle Bin empty / full (`shell32.dll` 32 / 33) | `user-trash` / `user-trash-full` |
| Start button flag (`user32.dll` 105, native 16/22/32) | `start-here`, whisker/applications-menu plugin icons |
| Start menu → Programs (`shell32.dll` 20) | all `applications-*` category icons (Win2K draws every Programs sub-folder with this icon) |
| Start menu → Documents / Settings / Search / Help / Run / Log Off / Shut Down | `document-open-recent` / `preferences-desktop` / `system-search` / `help-browser` / `system-run` / `system-log-out` / `system-shutdown` |
| Control Panel (`shell32.dll` 137) | `preferences-system`, `org.xfce.settings.manager` |
| Windows Update (`shell32.dll` 47) | `system-software-update`, `update-notifier`, `software-update-available` |
| Internet Explorer 5 (`shell32.dll` 512) | `web-browser`, `org.xfce.webbrowser`, `firefox` |
| Outlook Express 5 (`msimn.exe` 2) | `internet-mail`, `org.xfce.mailreader`, `thunderbird` |
| Windows Media Player 6.4 (`mplayer2.exe` 110) | `multimedia-video-player`, `multimedia-audio-player`, Parole, Rhythmbox |
| Notepad / Paint / Calculator / Command Prompt / Character Map | Mousepad / Ristretto (image viewer) / calculator / xfce4-terminal / character map |

## Full table
| Windows 2000 icon | Source (file : icon resource ID) | Frames used | Overrides these icon names |
|---|---|---|---|
| My Computer | `explorer.exe` : 100 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `computer`, `computer-symbolic`, `drive-harddisk-root` |
| My Documents | `mydocs.dll` : 100 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `user-home`, `folder-documents`, `user-home-symbolic`, `folder-documents-symbolic` |
| My Pictures | `mydocs.dll` : 101 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `folder-pictures`, `folder-images` |
| Desktop (Show Desktop) | `shell32.dll` : 35 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `user-desktop`, `desktop`, `org.xfce.panel.showdesktop`, `org.xfce.xfdesktop` |
| Recycle Bin (empty) | `shell32.dll` : 32 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `user-trash`, `trashcan_empty`, `user-trash-symbolic` |
| Recycle Bin (full) | `shell32.dll` : 33 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `user-trash-full`, `trashcan_full` |
| My Network Places | `shell32.dll` : 18 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `network-workgroup`, `network`, `network-workgroup-symbolic`, `gnome-fs-network` |
| Computer (on the network) | `shell32.dll` : 16 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `network-server` |
| Network folder / Web Folders | `shell32.dll` : 175 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `folder-remote`, `folder-remote-symbolic` |
| Map Network Drive | `shell32.dll` : 10 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `org.xfce.gigolo` |
| Folder (closed) | `shell32.dll` : 4 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `folder`, `inode-directory`, `folder-symbolic`, `org.xfce.panel.directorymenu`, `gnome-fs-directory` |
| Folder (open) | `shell32.dll` : 5 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `folder-open`, `folder-drag-accept`, `folder-visiting`, `gnome-fs-directory-accept` |
| Favorites folder | `shell32.dll` : 173 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `user-bookmarks`, `folder-saved-search` |
| Start menu: Documents | `shell32.dll` : 21 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `document-open-recent`, `folder-recent` |
| Start menu: Programs (program group) | `shell32.dll` : 20 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `applications-accessories`, `applications-development`, `applications-education`, `applications-engineering`, `applications-games`, `applications-graphics`, `applications-internet`, `applications-multimedia`, `applications-office`, `applications-other`, `applications-science`, `applications-system`, `applications-system-symbolic`, `applications-utilities`, `applications-electronics`, `applications-astronomy`, `applications-boardgames`, `applications-cardgames`, `applications-debugging`, `sgt-launcher` |
| Start menu: Settings | `shell32.dll` : 22 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `preferences-desktop`, `preferences-desktop-personal`, `preferences-other`, `preferences-system-hardware` |
| Control Panel | `shell32.dll` : 137 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `preferences-system`, `org.xfce.settings.manager`, `xfce4-settings-manager`, `gnome-control-center` |
| Administrative Tools | `shell32.dll` : 177 | 16px/4bpp, 32px/4bpp | `applications-administration`, `preferences-system-administration` |
| Windows logo (Start button) | `user32.dll` : 105 | 10px/4bpp, 12px/4bpp, 14px/4bpp, 16px/4bpp, 22px/4bpp, 32px/4bpp | `start-here`, `start-here-symbolic`, `org.xfce.panel.applicationsmenu`, `org.xfce.panel.whiskermenu`, `xfce4-whiskermenu`, `distributor-logo`, `org.xfce.about` |
| Taskbar & Start Menu | `shell32.dll` : 40 | 16px/4bpp, 32px/4bpp | `org.xfce.panel`, `org.xfce.PanelProfiles`, `org.xfce.panel.tasklist`, `menulibre`, `xfce4-panel`, `org.xfce.panel.systray` |
| Start menu: Search | `shell32.dll` : 23 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `system-search`, `system-search-symbolic`, `org.xfce.catfish`, `catfish`, `edit-find` |
| Start menu: Run... | `shell32.dll` : 25 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `system-run`, `system-run-symbolic`, `org.xfce.appfinder`, `xfce4-appfinder` |
| Start menu: Help | `shell32.dll` : 24 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `help-browser`, `help-contents`, `help-faq`, `org.gnome.Yelp`, `yelp`, `help-browser-symbolic` |
| Start menu: Log Off | `shell32.dll` : 45 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `system-log-out`, `system-log-out-symbolic`, `xfsm-logout`, `system-switch-user` |
| Start menu: Shut Down | `shell32.dll` : 28 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `system-shutdown`, `system-shutdown-symbolic`, `system-reboot`, `xfsm-shutdown`, `xfsm-reboot`, `org.xfce.panel.actions`, `application-exit` |
| Stand by (suspend) | `shell32.dll` : 26 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `system-suspend`, `system-hibernate`, `xfsm-suspend`, `xfsm-hibernate` |
| Lock (Lock Computer) | `shell32.dll` : 48 | 16px/4bpp, 32px/4bpp | `system-lock-screen`, `system-lock-screen-symbolic`, `xfsm-lock`, `changes-prevent` |
| Windows Update | `shell32.dll` : 47 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `system-software-update`, `update-manager`, `mintupdate`, `software-update-available`, `software-update-urgent`, `update-notifier` |
| Add/Remove Programs | `appwiz.cpl` : 1500 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `system-software-install`, `synaptic`, `software-properties`, `software-properties-gtk`, `jockey`, `livepatch`, `org.gnome.Software` |
| Add/Remove Programs: Set Program Access and Defaults (SP3) | `appwiz.cpl` : 1504 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `org.xfce.settings.default-applications`, `preferences-desktop-default-applications` |
| Display | `desk.cpl` : 100 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `preferences-desktop-display`, `org.xfce.settings.display`, `video-display`, `xfce4-display-settings` |
| Display (Appearance) | `desk.cpl` : 40 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `org.xfce.settings.appearance`, `preferences-desktop-theme`, `preferences-desktop-wallpaper`, `preferences-desktop-screensaver`, `org.xfce.ScreenSaver`, `org.xfce.xfwm4`, `org.xfce.xfwm4-tweaks`, `preferences-system-windows` |
| Mouse | `main.cpl` : 100 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `input-mouse`, `org.xfce.settings.mouse`, `preferences-desktop-peripherals`, `input-touchpad` |
| Keyboard | `main.cpl` : 200 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `input-keyboard`, `org.xfce.settings.keyboard`, `preferences-desktop-keyboard`, `preferences-desktop-keyboard-shortcuts`, `org.xfce.panel.xkb` |
| Accessibility Options | `access.cpl` : 110 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `preferences-desktop-accessibility`, `org.xfce.settings.accessibility` |
| Regional Options | `intl.cpl` : 200 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `preferences-desktop-locale`, `gnome-language-selector` |
| Date/Time | `timedate.cpl` : 200 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `preferences-system-time`, `time-admin`, `org.xfce.panel.clock` |
| Power Options | `powercfg.cpl` : 202 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `preferences-system-power`, `org.xfce.powermanager`, `xfce4-power-manager-settings` |
| Network and Dial-up Connections | `ncpa.cpl` : 1001 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `preferences-system-network`, `nm-connection-editor`, `network-manager` |
| Users and Passwords | `netplwiz.dll` : 102 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `system-users`, `config-users`, `users-admin` |
| User (Users and Passwords) | `netplwiz.dll` : 112 | 16px/4bpp, 32px/4bpp | `mugshot`, `avatar-default` |
| Fonts folder | `fontext.dll` : 1 | 16px/4bpp, 32px/4bpp | `preferences-desktop-font` |
| TrueType font file | `shell32.dll` : 156 | 16px/4bpp, 32px/4bpp | `font-x-generic`, `application-x-font-ttf`, `font-ttf`, `org.gnome.font-viewer` |
| Unplug or Eject Hardware | `hotplug.dll` : 100 | 16px/4bpp | `org.xfce.volman` |
| Registry Editor | `regedit.exe` : 100 | 16px/4bpp, 32px/4bpp | `org.xfce.settings.editor`, `dconf-editor` |
| Color profile (ICM) | `icmui.dll` : 100 | 16px/4bpp, 32px/4bpp | `org.xfce.settings.color`, `preferences-color` |
| Wireless Link | `irprops.cpl` : 129 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `blueman`, `bluetooth`, `bluetooth-active`, `preferences-system-bluetooth`, `blueman-device` |
| Scanners and Cameras (scanner) | `sticpl.cpl` : 101 | 16px/8bpp, 32px/8bpp | `scanner`, `org.gnome.SimpleScan`, `simple-scan` |
| Scanners and Cameras (camera) | `sticpl.cpl` : 104 | 16px/8bpp, 32px/8bpp | `camera-photo`, `camera-web` |
| Game Controllers | `joy.cpl` : 102 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `input-gaming` |
| Phone and Modem Options | `telephon.cpl` : 100 | 16px/4bpp, 32px/4bpp | `phone`, `modem` |
| Computer Management | `mycomput.dll` : 201 | 16px/4bpp, 32px/4bpp | `org.gnome.DiskUtility`, `gnome-disks` |
| Disk Cleanup | `cleanmgr.exe` : 104 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `org.gnome.baobab`, `baobab` |
| Notepad | `notepad.exe` : 2 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `accessories-text-editor`, `text-editor`, `org.xfce.mousepad`, `gvim` |
| Calculator | `calc.exe` : SC | 16px/4bpp, 32px/4bpp | `accessories-calculator`, `galculator`, `org.gnome.Calculator` |
| Character Map | `charmap.exe` : 111 | 16px/4bpp, 32px/4bpp | `accessories-character-map`, `gucharmap` |
| Paint | `mspaint.exe` : 2 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `image-viewer`, `org.xfce.ristretto`, `accessories-screenshot`, `org.xfce.screenshooter` |
| Command Prompt | `cmd.exe` : IDI_APPICON | 16px/4bpp, 32px/4bpp | `utilities-terminal`, `org.xfce.terminal`, `org.xfce.terminalemulator`, `org.xfce.terminal-settings`, `mini.xterm`, `xterm`, `terminal` |
| Internet Explorer 5 | `shell32.dll` : 512 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `web-browser`, `internet-web-browser`, `org.xfce.webbrowser`, `firefox`, `firefox-esr`, `browser` |
| Outlook Express 5 | `msimn.exe` : 2 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `internet-mail`, `mail-client`, `org.xfce.mailreader`, `xfce-mail`, `thunderbird`, `evolution` |
| Windows Media Player 6.4 | `mplayer2.exe` : 110 | 16px/4bpp, 32px/4bpp | `multimedia-video-player`, `multimedia-audio-player`, `org.xfce.parole`, `org.gnome.Rhythmbox3`, `rhythmbox`, `multimedia-player`, `totem` |
| Volume Control | `sndvol32.exe` : 300 | 16px/4bpp, 32px/4bpp | `multimedia-volume-control`, `xfce4-pulseaudio-plugin`, `org.pulseaudio.pavucontrol`, `pavucontrol` |
| Task Manager | `taskmgr.exe` : 107 | 16px/4bpp, 32px/4bpp | `utilities-system-monitor`, `org.xfce.taskmanager`, `org.xfce.panel.cpugraph`, `org.xfce.panel.systemload`, `gnome-system-monitor` |
| Windows Explorer (Search for Files and Folders) | `shell32.dll` : 46 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `system-file-manager`, `org.xfce.thunar`, `org.xfce.filemanager`, `thunar` |
| Minesweeper | `winmine.exe` : 100 | 32px/4bpp | `org.gnome.Mines`, `sgt-mines`, `gnome-mines` |
| Solitaire | `sol.exe` : 500 | 16px/4bpp, 32px/4bpp | `sgt-solo`, `sgt-pegs` |
| FreeCell | `freecell.exe` : 601 | 32px/4bpp | `aisleriot` |
| On-Screen Keyboard | `osk.exe` : APP_OSK | 16px/8bpp, 32px/8bpp, 48px/8bpp | `onboard`, `onboard-settings` |
| Chat | `winchat.exe` : PHONE1 | 32px/4bpp | `io.github.Hexchat`, `hexchat` |
| ClipBook Viewer | `clipbrd.exe` : 2 | 32px/4bpp | `xfce4-clipman-plugin`, `xfce4-clipman` |
| Application (program) | `shell32.dll` : 3 | 16px/4bpp, 32px/4bpp | `application-x-executable`, `application-x-desktop`, `org.xfce.panel.launcher`, `exec`, `application-x-ms-dos-executable` |
| CD drive with disc | `shell32.dll` : 166 | 32px/4bpp | `stock_xfburn`, `xfburn`, `media-optical-burn` |
| Application window | `user32.dll` : 100 | 16px/4bpp, 32px/4bpp | `org.xfce.panel.windowmenu` |
| Network connection activity | `netshell.dll` : 190 | 16px/4bpp | `org.xfce.panel.netload` |
| Hard disk drive | `shell32.dll` : 9 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `drive-harddisk`, `drive-harddisk-system`, `drive-harddisk-usb`, `drive-harddisk-symbolic` |
| Removable disk | `shell32.dll` : 8 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `drive-removable-media`, `drive-removable-media-usb`, `media-removable`, `media-flash`, `media-zip`, `drive-removable-media-symbolic` |
| 3.5" floppy | `shell32.dll` : 7 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `media-floppy` |
| CD-ROM drive | `shell32.dll` : 12 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `drive-optical`, `media-optical`, `media-optical-dvd`, `media-optical-symbolic`, `drive-optical-symbolic` |
| Audio CD | `shell32.dll` : 41 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `media-optical-cd-audio` |
| Printer | `shell32.dll` : 17 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `printer`, `printer-symbolic` |
| Network printer | `shell32.dll` : 139 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `printer-network` |
| Battery (device) | `batt.dll` : 2 | 16px/4bpp, 32px/4bpp | `battery` |
| Speakers (Sounds and Multimedia) | `mmsys.cpl` : 3004 | 16px/4bpp, 32px/4bpp | `audio-speakers`, `audio-card`, `preferences-desktop-sound` |
| Microphone | `mmsys.cpl` : 4369 | 16px/4bpp, 32px/4bpp | `audio-input-microphone` |
| Portable computer | `syssetup.dll` : 85 | 32px/4bpp | `computer-laptop` |
| Network adapter | `setupapi.dll` : 9 | 32px/4bpp | `network-wired`, `network-card` |
| Unknown file type | `shell32.dll` : 1 | 16px/4bpp, 32px/4bpp, 48px/4bpp | `unknown`, `application-octet-stream`, `inode-x-generic` |
| Text Document | `shell32.dll` : 152 | 16px/4bpp, 32px/4bpp, 48px/4bpp | `text-x-generic`, `text-plain` |
| Batch file | `shell32.dll` : 153 | 16px/4bpp, 32px/4bpp | `application-x-shellscript`, `text-x-script` |
| System file / DLL | `shell32.dll` : 154 | 16px/4bpp, 32px/4bpp, 48px/4bpp | `application-x-sharedlib`, `application-x-firmware`, `application-x-addon` |
| HTML document | `mshtml.dll` : 2661 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `text-html`, `application-xhtml+xml` |
| Bitmap image | `mspaint.exe` : 3 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `image-x-generic`, `image-bmp` |
| JPEG/GIF/PNG image (IE) | `mshtml.dll` : 2668 | 16px/4bpp, 32px/4bpp | `image-jpeg`, `image-png`, `image-gif` |
| Wave sound | `mplay32.exe` : 12 | 16px/4bpp, 32px/4bpp, 48px/4bpp | `audio-x-generic`, `audio-x-wav`, `audio-mpeg`, `audio-x-vorbis+ogg`, `audio-flac` |
| MIDI sequence | `mplay32.exe` : 15 | 16px/4bpp, 32px/4bpp, 48px/4bpp | `audio-midi`, `audio-x-midi` |
| Video clip | `mplay32.exe` : 11 | 16px/4bpp, 32px/4bpp, 48px/4bpp | `video-x-generic`, `video-mp4`, `video-x-msvideo`, `video-webm` |
| WordPad document | `wordpad.exe` : 154 | 16px/4bpp, 32px/4bpp | `x-office-document`, `application-rtf`, `application-msword` |
| Cabinet file | `cabview.dll` : 105 | 16px/4bpp, 32px/4bpp | `application-zip`, `application-x-compressed-tar`, `application-x-archive`, `application-x-7z-compressed`, `application-x-rar`, `engrampa` |
| Windows Installer package | `msi.dll` : 203_0 (= `msiexec.exe` 1) | 16px/8bpp, 32px/8bpp | `package-x-generic`, `application-x-deb`, `application-x-rpm`, `application-vnd.debian.binary-package` |
| Information | `user32.dll` : 104 | 32px/4bpp | `dialog-information`, `dialog-information-symbolic`, `gtk-dialog-info` |
| Warning | `user32.dll` : 101 | 32px/4bpp | `dialog-warning`, `dialog-warning-symbolic`, `gtk-dialog-warning` |
| Error | `user32.dll` : 103 | 32px/4bpp | `dialog-error`, `dialog-error-symbolic`, `gtk-dialog-error` |
| Question | `user32.dll` : 102 | 32px/4bpp | `dialog-question`, `dialog-question-symbolic`, `gtk-dialog-question` |
| Password / keys | `shell32.dll` : 194 | 32px/4bpp | `dialog-password` |
| Tray: Volume | `stobject.dll` : 230 | 16px/4bpp | `audio-volume-high`, `audio-volume-medium`, `audio-volume-low`, `audio-volume-high-symbolic`, `audio-volume-medium-symbolic`, `audio-volume-low-symbolic`, `audio-volume-high-panel`, `audio-volume-medium-panel`, `audio-volume-low-panel`, `audio-volume-low-zero`, `audio-volume-low-zero-panel` |
| Tray: Volume (muted) | `stobject.dll` : 231 | 16px/4bpp | `audio-volume-muted`, `audio-volume-off`, `audio-volume-muted-symbolic`, `audio-volume-off-symbolic`, `audio-volume-muted-panel`, `audio-volume-zero-panel`, `audio-volume-muted-blocking-panel`, `audio-volume-muted-blocked-panel` |
| Tray: AC power (plug) | `stobject.dll` : 200 | 16px/4bpp, 32px/4bpp | `ac-adapter`, `ac-adapter-symbolic`, `xfpm-ac-adapter`, `battery-full-charged`, `battery-full-charged-symbolic`, `battery-level-100-charged`, `battery-level-100-charged-symbolic`, `xfpm-battery-charged`, `xfpm-primary-charged`, `battery-charged` |
| Power Options: plugged in, charging | `powercfg.cpl` : 202 | 16px/8bpp, 32px/8bpp, 48px/8bpp | `battery-full-charging`, `battery-good-charging`, `battery-low-charging`, `battery-caution-charging`, `battery-empty-charging`, `battery-full-charging-symbolic`, `battery-good-charging-symbolic`, `battery-low-charging-symbolic`, `battery-caution-charging-symbolic`, `battery-empty-charging-symbolic`, `xfpm-battery-100-charging`, `xfpm-battery-080-charging`, `xfpm-battery-060-charging`, `xfpm-battery-040-charging`, `xfpm-battery-020-charging`, `xfpm-battery-000-charging`, `xfpm-primary-100-charging`, `xfpm-primary-080-charging`, `xfpm-primary-060-charging`, `xfpm-primary-040-charging`, `xfpm-primary-020-charging`, `xfpm-primary-000-charging`, `battery-level-100-charging`, `battery-level-90-charging`, `battery-level-80-charging`, `battery-level-70-charging`, `battery-level-60-charging`, `battery-level-50-charging`, `battery-level-40-charging`, `battery-level-30-charging`, `battery-level-20-charging`, `battery-level-10-charging`, `battery-level-0-charging`, `battery-level-100-charging-symbolic`, `battery-level-90-charging-symbolic`, `battery-level-80-charging-symbolic`, `battery-level-70-charging-symbolic`, `battery-level-60-charging-symbolic`, `battery-level-50-charging-symbolic`, `battery-level-40-charging-symbolic`, `battery-level-30-charging-symbolic`, `battery-level-20-charging-symbolic`, `battery-level-10-charging-symbolic`, `battery-level-0-charging-symbolic` |
| Tray: Network (sending + receiving) | `netshell.dll` : 190 | 16px/4bpp | `network-transmit-receive`, `network-transmit-receive-symbolic` |
| Tray: Network (sending) | `netshell.dll` : 191 | 16px/4bpp | `network-transmit`, `network-transmit-symbolic` |
| Tray: Network (receiving) | `netshell.dll` : 192 | 16px/4bpp | `network-receive`, `network-receive-symbolic` |
| Tray: Network (connected, idle) | `netshell.dll` : 193 | 16px/4bpp | `network-idle`, `network-idle-symbolic`, `network-wired-symbolic`, `nm-device-wired`, `nm-device-wired-secure`, `nm-device-wired-autoip`, `network-wired-activated`, `network-wireless`, `network-wireless-symbolic`, `network-wireless-connected`, `network-wireless-connected-symbolic`, `network-wireless-encrypted`, `network-wireless-encrypted-symbolic`, `network-wireless-signal-none`, `network-wireless-signal-weak`, `network-wireless-signal-ok`, `network-wireless-signal-good`, `network-wireless-signal-excellent`, `network-wireless-signal-none-symbolic`, `network-wireless-signal-weak-symbolic`, `network-wireless-signal-ok-symbolic`, `network-wireless-signal-good-symbolic`, `network-wireless-signal-excellent-symbolic`, `network-wireless-signal-weak-secure-symbolic`, `network-wireless-signal-ok-secure-symbolic`, `network-wireless-signal-good-secure-symbolic`, `network-wireless-signal-excellent-secure-symbolic`, `nm-device-wireless`, `nm-signal-00`, `nm-signal-0`, `nm-signal-25`, `nm-signal-50`, `nm-signal-75`, `nm-signal-90`, `nm-signal-100`, `nm-signal-00-secure`, `nm-signal-0-secure`, `nm-signal-25-secure`, `nm-signal-50-secure`, `nm-signal-75-secure`, `nm-signal-90-secure`, `nm-signal-100-secure`, `nm-signal-00-symbolic`, `nm-signal-25-symbolic`, `nm-signal-50-symbolic`, `nm-signal-75-symbolic`, `nm-signal-90-symbolic`, `nm-signal-100-symbolic`, `network-wireless-connected-00`, `network-wireless-connected-25`, `network-wireless-connected-50`, `network-wireless-connected-75`, `network-wireless-connected-100`, `network-vpn`, `network-vpn-symbolic`, `nm-vpn-active-lock`, `nm-vpn-lock` |
| Tray: Network cable unplugged / disconnected | `netshell.dll` : 195 | 16px/4bpp | `network-offline`, `network-offline-symbolic`, `network-error`, `network-error-symbolic`, `network-wired-disconnected`, `network-wired-offline`, `network-wired-offline-symbolic`, `network-wired-disconnected-symbolic`, `network-wireless-offline`, `network-wireless-offline-symbolic`, `network-wireless-disconnected`, `network-wireless-disconnected-symbolic`, `network-wireless-no-route`, `network-wireless-no-route-symbolic`, `network-wireless-hardware-disabled-symbolic`, `nm-no-connection`, `network-wireless-signal-none-secure-symbolic` |

## Judgement calls / notes

* **Explorer (Thunar)** uses shell32 46 (folder + magnifier, the Win2K "Search for Files or Folders"/Explorer-style
  icon) rather than explorer.exe 100, so the file manager is distinguishable from My Computer.
* **Image viewer = Paint** (`mspaint.exe` 2) as requested; Windows 2000's own default viewer was *Imaging*
  (`kodakimg.exe` 128, included in the dump) — swap the line in `mapping.tsv` if preferred.
* **xfconf Settings Editor = Registry Editor** (`regedit.exe` 100); **Removable Drives = Unplug or Eject Hardware**;
  **Bluetooth (Blueman) = Wireless Link** (Win2K's IrDA applet); **Gigolo = Map Network Drive**;
  **Disks = Computer Management**; **Disk Usage Analyzer = Disk Cleanup**; **Hexchat = Chat (winchat)**;
  **Onboard = On-Screen Keyboard**; **Clipman = ClipBook Viewer**; **MenuLibre/Panel = Taskbar & Start Menu**.
* **Tray network**: Win2K had no Wi-Fi signal icons. All connected states (wired, `nm-signal-*`,
  `network-wireless-signal-*`, VPN) use the classic "two monitors" connection icon (netshell 193, idle);
  transmit/receive use 190–192; every disconnected/offline/error state uses netshell 195 (red X).
  Signal strength remains visible in nm-applet's tooltip/menu. To keep strength bars instead, delete the
  `nm-signal-*` / `network-wireless-signal-*` names from the netshell 193 line and rebuild.
* **Tray volume**: stobject 230 (speaker) for all levels, 231 for muted — exactly as the Win2K tray.
  `-symbolic` and `-panel` aliases are included because xfce4-pulseaudio-plugin and the panel request them.
* **Tray power**: AC/charged = stobject 200 (plug, the Win2K tray "on AC power" icon); charging = powercfg.cpl 202.
  Discharge levels stay on Idk2k (see SOURCES.md: no Win2K battery-level icons in the dump).
* **Dialogs**: user32.dll 101–104 (the real MessageBox icons; native 16/32 only — 48 and HiDPI sizes are
  nearest-neighbour 3×/2× upscales).
* **Automatic Updates tray icon** (`wuauclt.exe` 301, SP3+) was rejected: it is XP-era artwork with 32-bpp frames.
* **Not remapped** (no Win2K equivalent): 37 Simon Tatham puzzle icons (except Mines→Minesweeper,
  Solo/Pegs→Solitaire), Sudoku, Transmission, LibreOffice, GIMP, Atril, weather, toolbar actions.
