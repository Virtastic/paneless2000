<!-- written by qa/map/recount.py: change qa/map/later.tsv or qa/map/features-top.md instead -->

# Features

Which Windows 2000 functions are there, and which part of the Linux system does the work. The list was made from the original's own program files and
help books. The functions were then tried in virtual machines, not on a real Pixelbook.

- **Yes:** it was tried and works.
- **Partly:** the main use works, something about it is missing.
- **Not tested:** it is there, but nobody could try it, mostly for want of the hardware.
- **Greyed out:** you see the control, but there is nothing real behind it.
- **Not possible:** the thing does not exist any more, for example IPX networks or 16-bit MS-DOS commands inside the Command Prompt.

Where a row names no part, the program does the work itself. Parts that only exist on Windows 2000 Server are not listed.

## What is not there

| | Why |
|---|---|
| NetMeeting's calls to programs of its own time (H.323) | nothing in Ubuntu speaks it any more; NetMeeting here calls other computers with this system and today's SIP programs |
| Some parts of a company domain | most group policies, roaming profiles and the Directory folder; joining, logon, shares and printers work (tried with a Samba controller, not a real Windows server) |
| Compressed files | the disk's file system cannot compress |
| Programs with their own drivers or copy protection | Wine cannot load Windows drivers |

## In numbers

| Area | Works | Partly | Greyed out | Not tested | Missing | Not possible |
|---|---|---|---|---|---|---|
| [Control Panel](#controlpanel) | 163 | 9 | 5 | 3 | 1 | 0 |
| [Administrative Tools](#consoles) | 187 | 15 | 10 | 0 | 6 | 4 |
| [Explorer, network and sharing](#shellnet) | 137 | 6 | 8 | 4 | 6 | 3 |
| [Programs and accessories](#programs) | 344 | 15 | 8 | 2 | 4 | 3 |
| [Command Prompt](#cmdline) | 120 | 9 | 0 | 0 | 0 | 1 |
| **All** | **993** | **57** | **32** | **11** | **17** | **11** |

<a id="controlpanel"></a>

## Control Panel

<details>
<summary><b>181 functions</b></summary>

| Function | Where | What does the job | Works |
|---|---|---|---|
| StickyKeys and its settings | Control Panel > Accessibility Options > Keyboard | X server XKB | yes |
| StickyKeys shortcut (Shift five times), question, icon in the notification area | keyboard | tray reads raw key events | yes |
| "Make sounds when modifier key is pressed" | Control Panel > Accessibility Options > Keyboard > StickyKeys Settings | tray plays the tones | yes |
| FilterKeys, times, test field | Control Panel > Accessibility Options > Keyboard | X server XKB | yes |
| FilterKeys shortcut (right Shift 8 seconds), icon | keyboard | tray | yes |
| ToggleKeys | Control Panel > Accessibility Options > Keyboard | tray plays a high or a low tone for Caps, Num and Scroll Lock | yes |
| ToggleKeys shortcut (Num Lock 5 seconds) | keyboard | tray | yes |
| Show extra keyboard help in programs | Control Panel > Accessibility Options > Keyboard |  | yes |
| SoundSentry and its settings | Control Panel > Accessibility Options > Sound | window manager flash | yes |
| ShowSounds | Control Panel > Accessibility Options > Sound |  | yes |
| High Contrast and its settings | Control Panel > Accessibility Options > Display | colour scheme written for this user (schemes/apply) | yes |
| High Contrast shortcut (left Alt + left Shift + Print Screen) | keyboard | tray, raw key events | yes |
| MouseKeys and speeds | Control Panel > Accessibility Options > Mouse | X server XKB | yes |
| MouseKeys shortcut (left Alt + left Shift + Num Lock) | keyboard | tray | yes |
| Turn off accessibility features after idle for N minutes | Control Panel > Accessibility Options > General | X idle time, checked every 20 s | yes |
| Give warning message / make a sound when turning a feature on | Control Panel > Accessibility Options > General | tray | yes |
| SerialKey devices | Control Panel > Accessibility Options > General | none (serial input devices need a driver) | greyed out |
| Apply all settings to logon desktop / to defaults for new users | Control Panel > Accessibility Options > General | greeter runs as another user | yes |
| Accessibility Wizard, all pages | Start > Programs > Accessories > Accessibility | xfconf (AccessX, icon size, pointers), GTK scheme, marco, tray.conf | yes |
| Utility Manager: status, Start, Stop | Start > Accessibility; Windows+U | our window; starts Magnifier and Narrator | yes |
| Magnifier | Start > Accessibility | our magnifier window | yes |
| Narrator | Start > Accessibility | speech output | yes |
| On-Screen Keyboard | Start > Accessibility | Onboard | yes |
| Add/Remove Hardware Wizard | Control Panel | our wizard, Device Manager | yes |
| Change or Remove Programs: list, Remove | Control Panel > Add/Remove Programs | package system | yes |
| Support information, Sort by | Control Panel > Add/Remove Programs | package data | yes |
| Add New Programs | Control Panel > Add/Remove Programs | package tools | yes |
| Add/Remove Windows Components | Control Panel > Add/Remove Programs | package tools | yes |
| Date, time | Control Panel > Date/Time | timedatectl | yes |
| Time zone, daylight saving | Control Panel > Date/Time | timedatectl; clock follows at once | yes |
| Wallpaper, Browse, Picture Display | Control Panel > Display > Background | desktop wallpaper | yes |
| Pattern | Control Panel > Display > Background |  | yes |
| Screen saver, wait, password, preview, settings | Control Panel > Display > Screen Saver | xfce4-screensaver | yes |
| All 36 colour schemes of the CD | Control Panel > Display > Appearance | own copy of the theme for this user: GTK, window frames, our own programs | yes |
| Item, Size, Color, Font, Bold, Italic | Control Panel > Display > Appearance |  | yes |
| Click on a part of the preview chooses the item | Control Panel > Display > Appearance |  | yes |
| Color button: 20 colours, Other... | Control Panel > Display > Appearance | own list, Color box | yes |
| Save As, Delete a scheme | Control Panel > Display > Appearance | file in the user's folder | yes |
| Schemes in programs with their own colours (Internet Explorer, Outlook Express, Word, Excel, consoles' web pages) |  | Firefox, Thunderbird, LibreOffice | partly |
| Colours of the log on box after a scheme change | log on | greeter | yes |
| Active Desktop, web page as wallpaper | Control Panel > Display > Web |  | yes |
| Effects: transition, large icons, smooth fonts, window contents | Control Panel > Display > Effects | animations module, settings service | yes |
| Change Icon, all colours for icons | Control Panel > Display > Effects |  | yes |
| Hide keyboard navigation indicators | Control Panel > Display > Effects |  | yes |
| Screen area, 15 second question | Control Panel > Display > Settings | xrandr | yes |
| Several monitors: icons, drag, Extend, Primary, Identify, 15 second question | Control Panel > Display > Settings | xrandr, stored in the display profile | yes |
| Advanced: Adapter, Monitor, List All Modes | Control Panel > Display > Settings | xrandr | yes |
| Advanced: Troubleshooting (acceleration), Color Management | Control Panel > Display > Settings | accel.py + root helper; colourprof.py over colord | yes |
| Fax: user information, cover pages, status monitor | Control Panel > Fax |  | yes |
| General: single or double click | Control Panel > Folder Options > General | our Explorer | yes |
| General: web content in folders, same or own window | Control Panel > Folder Options > General | our Explorer | yes |
| Active Desktop choice | Control Panel > Folder Options > General |  | yes |
| View: hidden files, extensions, path in title | Control Panel > Folder Options > View | our Explorer | yes |
| View: the other settings, Like Current Folder, Reset | Control Panel > Folder Options > View | our Explorer | partly |
| File Types: list, New, Delete, Change, Advanced | Control Panel > Folder Options > File Types | MIME database | yes |
| Offline Files | Control Panel > Folder Options > Offline Files |  | yes |
| Fonts folder: install | Control Panel > Fonts | fontconfig | yes |
| Fonts folder: open, delete, List Fonts By Similarity | Control Panel > Fonts | fontconfig | yes |
| List, test page | Control Panel > Game Controllers | joystick devices | yes |
| Calibrate, Add, Remove | Control Panel > Game Controllers | possible (evdev-joystick) | partly |
| General: home page, temporary files, history, colours, fonts, languages, accessibility | Control Panel > Internet Options > General | Firefox settings | yes |
| Security, Content, Connections, Programs, Advanced | Control Panel > Internet Options > | Firefox settings, NetworkManager | partly |
| Repeat delay, rate, cursor blink | Control Panel > Keyboard > Speed | X server | yes |
| Input locales, Add, Remove, default, hot key | Control Panel > Keyboard > Input Locales | X keyboard layouts | yes |
| Language icon in the notification area | taskbar | tray | yes |
| Caps Lock off by Caps Lock or Shift | Control Panel > Keyboard > Input Locales | XKB option shift:breaks\_caps | yes |
| Right- or left-handed, double-click speed | Control Panel > Mouse > Buttons | libinput, GTK | yes |
| Single click or double click to open | Control Panel > Mouse > Buttons | Explorer, desktop | yes |
| Pointer schemes | Control Panel > Mouse > Pointers | cursor theme | yes |
| Single pointers: Browse (.cur, .ani), Use Default, Save As, Delete | Control Panel > Mouse > Pointers | own pointer theme in ~/.icons | yes |
| Pointer shadow, Snap to default | Control Panel > Mouse > Pointers, Motion |  | yes |
| Speed, acceleration (mouse and touchpad) | Control Panel > Mouse > Motion | libinput | yes |
| Folder, status, Enable, Disable | Control Panel > Network and Dial-up Connections | NetworkManager | yes |
| Dialing Rules | Control Panel > Phone and Modem Options > Dialing Rules |  | yes |
| Modems, Advanced | Control Panel > Phone and Modem Options > | ModemManager | yes |
| Schemes with the CD's own times | Control Panel > Power Options > Power Schemes | power manager | yes |
| Alarms: defaults 10 % and 3 % | Control Panel > Power Options > Alarms | tray | yes |
| Critical alarm really goes to standby | Control Panel > Power Options > Alarms | UPower, traywatch.py | yes |
| Power Meter | Control Panel > Power Options > Power Meter | UPower | yes |
| Advanced: icon, password, buttons, lid | Control Panel > Power Options > Advanced | power manager | yes |
| Hibernate | Control Panel > Power Options > Hibernate | needs swap as large as memory and a resume entry | yes |
| UPS | Control Panel > Power Options > UPS | none (package nut) | yes |
| Printers folder, Add Printer | Control Panel > Printers | CUPS | yes |
| Your locale | Control Panel > Regional Options > General | LC\_\* variables, taskbar clock | yes |
| Changing single formats (Numbers, Currency, Time, Date) | Control Panel > Regional Options > | the locale's own formats, shown only | yes |
| Input Locales | Control Panel > Regional Options > Input Locales | X keyboard layouts | yes |
| Scanners and Cameras: list, Add | Control Panel | SANE | yes |
| Scanner events, Properties, Troubleshoot | Control Panel |  | greyed out |
| Scheduled Tasks folder, wizard, properties | Control Panel | systemd timers | yes |
| Sound events, schemes, volume | Control Panel > Sounds and Multimedia > Sounds | sound theme, PipeWire | yes |
| Preferred devices | Control Panel > Sounds and Multimedia > Audio | PipeWire | yes |
| Audio > Advanced, Use only preferred devices | Control Panel > Sounds and Multimedia > Audio |  | yes |
| Hardware list | Control Panel > Sounds and Multimedia > Hardware | Device Manager | yes |
| General, Network Identification, computer name | Control Panel > System > | hostnamectl | yes |
| Join a domain, Network ID | Control Panel > System > Network Identification |  | yes |
| Hardware Profiles | Control Panel > System > Hardware |  | greyed out |
| User Profiles: Delete, Change Type, Copy To | Control Panel > System > User Profiles | the same | yes |
| Environment Variables | Control Panel > System > Advanced | environment.d, /etc/environment | yes |
| Performance Options, Startup and Recovery | Control Panel > System > Advanced | swap, GRUB | yes |
| Add, Remove, Properties, Set Password, automatic log on | Control Panel > Users and Passwords > Users | accounts, LightDM | yes |
| Advanced User Management | Control Panel > Users and Passwords > Advanced | Computer Management | yes |
| Require Ctrl+Alt+Del before logging on | Control Panel > Users and Passwords > Advanced | possible in our own greeter | yes |
| Certificates | Control Panel > Users and Passwords > Advanced |  | yes |
| Desktop Themes | Control Panel |  | yes |
| Letters choose in open drop-down lists, chosen line in sight | every dialog | our GTK module | yes |
| Appearance: style, icons, fonts, font smoothing | Control Panel > Display > Appearance, Effects | xsettings | yes |
| Appearance: window scaling (HiDPI) | Control Panel > Display > Appearance (Large) and set-up | paneless-hidpi | yes |
| Display: resolution, refresh rate | Control Panel > Display > Settings, Advanced | xrandr | yes |
| Display: second monitor, arrange, primary | Control Panel > Display > Settings | xrandr | yes |
| Display: mirror the picture |  | xrandr, adapter.py, newmonitor.py | yes |
| Display: rotation |  | xrandr, adapter.py | yes |
| Desktop: wallpaper, icons shown, icon size | Control Panel > Display > Background, Effects | xfdesktop | yes |
| Desktop: menu on right click | desktop | xfdesktop | yes |
| Panel: rows, position, hide, lock | Taskbar and Start Menu Properties; drag | xfce4-panel | yes |
| Panel: add plug-ins, second panel | taskbar menu > Toolbars | xfce4-panel | yes |
| Window Manager: style, title font, button layout | Control Panel > Display > Appearance | marco | yes |
| Window Manager: keyboard shortcuts |  | marco, xfce4-keyboard-shortcuts | yes |
| Keyboard: repeat, blink, layouts | Control Panel > Keyboard | X server | yes |
| Keyboard: compose key |  | XKB option | greyed out |
| Mouse and touchpad: speed, buttons, pointer | Control Panel > Mouse | libinput | yes |
| Touchpad: tap, natural scrolling, off while typing | Control Panel > Mouse (a maker's page in Windows 2000) | pixelbook-touchpad.conf | yes |
| Colour profiles | Control Panel > Display > Settings > Advanced > Color Management | colourprof.py over colord | yes |
| Power: display off, standby, lid, buttons, brightness when idle | Control Panel > Power Options | power manager | yes |
| Power: brightness slider | keys only | power manager | not tested |
| Power: battery and device list | Control Panel > Power Options > Power Meter | UPower | yes |
| Screen lock, lock delay, lock before sleep | Control Panel > Display > Screen Saver; Power > Advanced | light-locker, xfce4-screensaver | yes |
| Default applications: browser, mail | Internet Options > Programs | xfce4 helpers, xdg-mime | yes |
| Default applications: file types | Folder Options > File Types; Open With | xdg-mime | yes |
| Session and Startup: programs at start | Start > Programs > Startup | autostart folder | yes |
| Removable drives: mount, open | My Computer; opens by itself | thunar-volman | yes |
| Removable drives: audio CD, camera, blank disc | CD Player, Scanners and Cameras | thunar-volman | not tested |
| Log on screen: greeter settings | none (log on box is fixed) | own greeter | yes |
| Language support | Control Panel > Regional Options > General | language-selector parts | yes |
| Input method (Chinese, Japanese, Korean) | Regional Options > Input Locales | IBus/fcitx not installed | yes |
| Software sources, mirror |  | software-properties-gtk, hidden | no |
| Automatic updates | Control Panel > Automatic Updates | unattended-upgrades | yes |
| Additional drivers | Device Manager > Update Driver | opens Windows Update window | partly |
| Install, remove programs | Control Panel > Add/Remove Programs | apt | yes |
| Bluetooth | Control Panel > Bluetooth | BlueZ | not tested |
| Audio devices, volume | Sounds and Multimedia > Audio; Volume Control | PipeWire | yes |
| Audio profiles (HDMI, headset, off), balance per port |  | sounddev.py over PipeWire/WirePlumber | partly |
| Network connections, Wi-Fi, VPN, proxy | Network and Dial-up Connections; Internet Options > Connections | NetworkManager | yes |
| Printers | Control Panel > Printers | CUPS | yes |
| Date and time, internet time | Control Panel > Date/Time | timedatectl | yes |
| Users and groups | Users and Passwords; Computer Management | accounts | yes |
| Accessibility: assistive technologies, key help | Accessibility Options; Utility Manager | XKB, Orca | yes |
| Settings editor | regedit | xfconf | partly |
| Menu editor | Taskbar and Start Menu Properties > Advanced | ~/Start Menu | yes |
| Terminal preferences | console window > Properties | own console | yes |
| Disks | Computer Management > Disk Management | UDisks2 | yes |
| Tablet mode, on-screen keyboard settings | Accessibility > On-Screen Keyboard | pixelbook-tablet, Onboard | partly |
| First log on: the taskbar comes and stays | Log on | xfce4-panel, startmenu-panel-setup | yes |
| Display > Background > Pattern, Pattern Editor | Control Panel > Display | own pictures drawn from the CD's patterns | yes |
| Turn the picture; same picture on all monitors | Display > Settings > Advanced | xrandr | yes |
| Sounds and Multimedia > Audio > Advanced: Speakers, Performance | Control Panel > Sounds and Multimedia | PipeWire card profiles | partly |
| Drop-down lists and number boxes by keyboard | every Control Panel page | w2kdlg | yes |
| Show My Documents on the Desktop; Internet Explorer icon on the desktop | Folder Options > View; Internet Options > Advanced | shortcut files | yes |
| Printing from Notepad and a printer test page | Printers | CUPS | yes |
| Users and Passwords > Advanced > Advanced opens Local Users and Groups | Control Panel > Users and Passwords | paneless consoles | yes |
| Add/Remove Programs opens once | Control Panel > Add/Remove Programs | paneless-cpl2 | yes |
| Left-handed mouse | Mouse > Buttons | libinput | yes |
| pushd \\server\share gives a drive letter | Command Prompt | GVfs, SUBST table | yes |
| Log off, wrong password at log on, first log on of a second user | Shut Down Windows; Log On to Windows | lightdm, Xfce session | yes |
| Stand by from Shut Down Windows, waking, unlocking; shutting down | Shut Down Windows | systemd suspend, lock screen | yes |
| paneless-session-setup --force (update of a user) | none: our own step | startmenu-panel-setup | yes |
| Service pack must be installed separately |  |  | yes |
| Service pack download with progress, cancel, resume |  |  | yes |
| Service pack installation from Windows Update |  |  | yes |
| Service pack removal in Add/Remove Programs |  |  | yes |
| Service pack signature check |  |  | yes |
| Service pack replay and downgrade |  |  | yes |
| Service pack in Installation History |  |  | yes |
| Service pack notice of Automatic Updates |  |  | yes |
| Service pack name in winver, System Properties |  |  | yes |
| Windows Update when no service pack can be reached |  |  | yes |
| control desk.cpl,,3 and rundll32 ... .cpl,applet,page (Start > Run, Command Prompt, rundll32) |  |  | yes |
| Printer Properties > Security |  |  | yes |
| Printer Properties > Advanced: Available from ... To |  |  | yes |
| document Properties > Schedule |  |  | yes |
| Shared as for printers made outside the wizard |  |  | yes |
| Utility Manager: Run in secure mode |  |  | greyed out |

</details>

<a id="consoles"></a>

## Administrative Tools

<details>
<summary><b>222 functions</b></summary>

| Function | Where | What does the job | Works |
|---|---|---|---|
| Administrative Tools folder | Start > Settings > Control Panel > Administrative Tools | folder with 5 consoles | partly |
| Component Services, dcomcnfg | Start > Settings > Control Panel > Administrative Tools | nothing: there is no COM+ | partly |
| Data Sources (ODBC) | Start > Settings > Control Panel > Administrative Tools | libodbc2 without any driver | yes |
| Telnet Server Administration | Start > Settings > Control Panel > Administrative Tools | no telnet server | no |
| compmgmt.msc | Start > Run | computer management console | yes |
| eventvwr.msc | Start > Run | event viewer console | yes |
| services.msc | Start > Run | services console | yes |
| perfmon.msc | perfmon.msc | snap\_perf.py | yes |
| secpol.msc | Start > Run | local security policy console | yes |
| certmgr.msc | certmgr.msc | ~/.pki/nssdb through libnss3 (owncerts.py, certwiz.py) | yes |
| devmgmt.msc | Start > Run | Device Manager console | yes |
| diskmgmt.msc | diskmgmt.msc | lsblk, udev | yes |
| lusrmgr.msc | Start > Run | Local Users and Groups console | yes |
| fsmgmt.msc | Start > Run | Shared Folders console | yes |
| msinfo32.msc | Start > Run | System Information console | yes |
| dfrg.msc | Start > Run | Disk Defragmenter | yes |
| gpedit.msc | Start > Run | snap\_gpedit.py, /etc/paneless/policies.json, read by the programs themselves | yes |
| wmimgmt.msc | Start > Run |  | yes |
| ciadv.msc | Start > Run | console.py ciadv: the Indexing Service page as a console of its own | yes |
| ntmsmgr.msc | Start > Run |  | yes |
| ntmsoprq.msc | Start > Run |  | yes |
| comexp.msc | Start > Run |  | not possible |
| faxserv.msc, Fax Service Management | Fax |  | yes |
| mmc without a console: own consoles, Add/Remove Snap-in | Start > Run > mmc | paneless-mmc (mmcauthor.py), .msc files of our own | yes |
| Console menu: New, Open, Save, Save As | Performance | the consoles' own files | yes |
| Favorites tab, Organize Favorites | mmc | in the .msc file | yes |
| Taskpad views and tasks | mmc | menu commands of the snap-in, programs, favorites | yes |
| New Window from Here | mmc | a second child window | yes |
| View > Choose Columns (Modify Columns): hide, order | every list | stored per console | yes |
| View > Large Icons, Small Icons, List, Detail | every list | same list | yes |
| Export List | every list | text file | yes |
| Type the first letters to find a row | every list |  | yes |
| View > Customize: hide toolbars, tree | every console | the console window | yes |
| F1, Help > Help Topics | every console | message with the text of the snap-in | yes |
| Computer Management: all 36 pages | Computer Management | real data or a text that says why not | yes |
| Connect to another computer | Computer Management > Action |  | yes |
| WMI Control | Computer Management > Services and Applications |  | partly |
| Indexing Service | Computer Management > Services and Applications | plocate, updated every day | yes |
| Removable Storage (30 help pages) | Computer Management > Storage |  | partly |
| Logical Drives | Computer Management > Storage | lsblk | yes |
| Logical Drives > Properties: label, security | Computer Management | the shell's drive sheet (driveprops), UDisks | yes |
| System Information: Summary, Resources, Components | msinfo32; Computer Management | /proc, /sys, udev | yes |
| System Information: Software Environment | msinfo32 | /proc, units, startup files | yes |
| Tools > Windows menu | msinfo32 > Tools | starts our windows | yes |
| Save As Text File | msinfo32 > Action | text file | yes |
| Save As System Information File, open one | msinfo32 > Action | our own .nfo file (all pages) | yes |
| Find | msinfo32 > Action |  | yes |
| Print | msinfo32 > Action |  | yes |
| Basic and Advanced view | msinfo32 > View |  | yes |
| System Monitor: chart, histogram, report, counters | Performance | /proc, /sys | yes |
| Counter Logs, Alerts | Performance | systemd user units, CSV | yes |
| Trace Logs | Performance |  | not possible |
| Shares, Sessions, Open Files; 10 help pages | Shared Folders | Samba, not installed | yes |
| Tree, by type | Device Manager | sysfs, udev | yes |
| View by connection | Device Manager > View | sysfs | yes |
| Resources by type, hidden devices | Device Manager > View | sysfs, /proc/interrupts | yes |
| Disable, Enable | Device Manager | driver unbind, bind | yes |
| Update Driver | Device Manager | Windows Update window | yes |
| Scan for hardware changes | Device Manager > Action | the device list read anew | yes |
| Uninstall | Device Manager |  | greyed out |
| Resources page: look | Device Manager > Properties | sysfs | yes |
| Resources page: change by hand | Device Manager > Properties |  | not possible |
| Print | Device Manager > View |  | yes |
| USB hub: Power and Bandwidth pages | Device Manager > Properties | lsusb data from sysfs | yes |
| Power Management page of a device | Device Manager > Properties | power/wakeup of the device, udev rule | yes |
| Non-Plug and Play drivers: start, stop | Device Manager > hidden devices | kernel modules | yes |
| New User, Delete, Set Password | Local Users and Groups | useradd, gpasswd, chage; asks for the password | yes |
| Groups: New Group, members, Delete | Local Users and Groups | useradd, gpasswd, chage; asks for the password | yes |
| Account disabled, cannot change password, groups of a user | Local Users and Groups | useradd, gpasswd, chage; asks for the password | yes |
| Rename a user | Local Users and Groups | usermod, groupmod through paneless-lusrmgr-helper | yes |
| Profile page: path, logon script, home folder | Local Users and Groups | home folder of the account (usermod -d -m) | yes |
| Password Policy: look | Local Security Policy > Account Policies | login.defs, pam\_unix | yes |
| Password Policy: change | Local Security Policy > Account Policies | login.defs, libpam-pwquality (not installed) | yes |
| Account Lockout Policy | Local Security Policy > Account Policies | pam\_faillock (not in use) | yes |
| Audit Policy | Local Security Policy > Local Policies | systemd journal | partly |
| User Rights Assignment | Local Security Policy > Local Policies | polkit rules | partly |
| Security Options: look | Local Security Policy > Local Policies | logon screen, kernel, swap, Samba client | yes |
| Do not display last user name in logon screen | Local Security Policy > Security Options | /etc/lightdm/paneless-greeter.conf | yes |
| Message title and text for users attempting to log on | Local Security Policy > Security Options | the logon screen has no such box | yes |
| Public Key Policies, IP Security Policies | Local Security Policy |  | partly |
| Certificates: trusted roots, open one | certmgr.msc | /etc/ssl/certs | yes |
| Certificates: Export | certmgr.msc | .cer file | yes |
| Security Templates, Security Configuration and Analysis | mmc |  | partly |
| Group Policy | gpedit.msc | the same | yes |
| Read the three logs, details, sort, refresh | Event Viewer | systemd journal | yes |
| Filter | Event Viewer > View |  | yes |
| Find | msinfo32 > Action | search over all pages | yes |
| Save Log File As (.evt, .txt, .csv) | Event Viewer > Action | real .evt format | yes |
| Open Log File, New Log View | Event Viewer > Action | .evt file | yes |
| Log size, Restore Defaults | Event Viewer > Properties | journald, asks for the password | yes |
| Clear all Events | Event Viewer > Action | journalctl | yes |
| Select another computer | Event Viewer |  | yes |
| Audit files and folders; halt when the log is full | Event Viewer | auditd, not installed | partly |
| Start, Stop, Restart, startup type | Services | systemd | yes |
| Pause, Resume | Services | systemctl freeze, thaw; asks for the password | yes |
| Recovery page: restart after a failure | Services > Properties | systemd drop-in, asks for the password | yes |
| Log On page | Services > Properties | unit file | greyed out |
| Hardware profile per service | Services > Properties > Log On |  | greyed out |
| Dependencies page | Services > Properties | systemd | yes |
| End Task, End Process, Set Priority, Switch To, New Task, Tile | Task Manager | /proc, signals, renice | yes |
| Select Columns | Task Manager > View | /proc | yes |
| Set Affinity | Task Manager > Processes | sched\_setaffinity | yes |
| Update Speed, Go To Process, Cascade | Task Manager menus |  | yes |
| End Process Tree | Task Manager > Processes | SIGKILL to the process and its children | yes |
| Debug | Task Manager > Processes | no debugger | greyed out |
| Icon in the notification area, Always On Top, Hide When Minimized | Task Manager > Options | window manager, tray icon | yes |
| taskman | Start > Run | opens Task Manager | yes |
| Change a value, Find | Registry Editor | GSettings, xfconf | yes |
| Import | Registry Editor > Registry | xfconf | yes |
| Export | Registry Editor > Registry | REGEDIT4 file | yes |
| Favorites | Registry Editor > Favorites | own list per user | yes |
| Add, rename, delete a key or value | Registry Editor > Edit | keys belong to the programs | yes |
| Right-click menus of keys and values | Registry Editor |  | yes |
| Copy Key Name | Registry Editor > Edit | clipboard | yes |
| Print | Device Manager > View | the printer of the system | yes |
| Connect, Disconnect Network Registry | Registry Editor > Registry |  | greyed out |
| regedt32: own window, hives, permissions, auditing, ownership | Start > Run > regedt32 | opens regedit | partly |
| Create, delete, format, label, Mark Active, check | Disk Management | UDisks | yes |
| Change Drive Letter and Path | Disk Management | udev property, /etc/paneless/drive-letters.conf, Explorer, cmd | yes |
| Rescan Disks, Refresh | Disk Management > Action | UDisks2 | yes |
| View > Top, Bottom, Settings, All Drive Paths | Disk Management > View | the window itself | yes |
| Dynamic disks, volumes over several disks (24 help pages) | Disk Management | LVM, mdadm could | no |
| dxdiag: 6 pages | Start > Run > dxdiag | /proc, Mesa, PipeWire | yes |
| dxdiag: Test DirectSound | dxdiag > Sound | plays through PipeWire | yes |
| dxdiag: Save All Information | dxdiag | dxdiag.py | yes |
| Dr. Watson: settings, list, View, Clear | Start > Run > drwtsn32 | own log of crashes | yes |
| Program Error box and log after a crash | by itself | journal, coredump message | yes |
| File Signature Verification: scan, list, log | Start > Run > sigverif | checksums of the installed packages | yes |
| Driver Verifier | Start > Run > verifier |  | no |
| sfc | Command Prompt | package check | yes |
| syskey | Start > Run > syskey |  | partly |
| Backup page, Restore page | Backup | tar.zst | yes |
| Backup Wizard | Backup |  | yes |
| Restore Wizard | Backup |  | yes |
| Schedule a backup | Backup > Schedule Jobs; wizard > Advanced | systemd user timer | yes |
| Backup type: Normal, Copy, Incremental, Differential, Daily | Backup > Options | tar with a list of what was saved before | yes |
| Options: exclude files, restore options, log | Backup > Tools > Options | ntbackup\_options.py | yes |
| System State | Backup | /etc, package list, boot files, through the password | yes |
| Emergency Repair Disk | Backup |  | greyed out |
| Disk Cleanup | Accessories > System Tools | trash, caches | yes |
| Defragment, Analyze | Accessories > System Tools | e4defrag, TRIM | yes |
| Scheduled Task Wizard, one time only | Scheduled Tasks | systemd user timer | yes |
| Triggers: daily, weekly, monthly | Scheduled Tasks wizard | systemd timers | yes |
| Triggers: when my computer starts, when I log on | Scheduled Tasks wizard | systemd user units | yes |
| Trigger: when idle; idle and power settings | Scheduled Tasks > Properties | watcher on the session's idle time, battery of the system | yes |
| Change a task: Run, schedule, enabled | Scheduled Tasks > Properties |  | yes |
| Run now, delete | Scheduled Tasks | systemctl --user | yes |
| End Task | Scheduled Tasks | systemctl --user stop | yes |
| Advanced: Stop, Pause Task Scheduler, notify of missed tasks | Scheduled Tasks > Advanced | the timers themselves; .stopped/.paused | yes |
| Advanced: View Log | Scheduled Tasks > Advanced | SchedLgU.Txt | yes |
| Advanced: AT Service Account; remote tasks | Scheduled Tasks > Advanced |  | greyed out |
| Windows Installer: install, repair, remove a package | double click .msi; msiexec | Wine | yes |
| Boot menu, F8 hint | start | GRUB | yes |
| Safe Mode (3 kinds), VGA mode, boot log, debugging mode | F8 | kernel options | yes |
| Last Known Good Configuration | F8 | GRUB entry with the kernel before the newest one | yes |
| Recovery Console | set-up CD | rescue shell of the set-up stick, F8 | partly |
| Startup and Recovery | System > Advanced | kernel.panic; GRUB through update-grub | yes |
| Virtual memory | System > Advanced > Performance Options | compressed swap in memory (zram) | yes |
| Performance Options: foreground, background | System > Advanced | scheduler | yes |
| Registry size | System > Advanced | no limit | not possible |
| Memory dump | System > Advanced > Startup and Recovery | kdump, not installed | greyed out |
| Environment Variables | System > Advanced | environment.d | yes |
| User profiles: delete, copy, change type | System > User Profiles | paneless-lusrmgr-helper profile-delete | yes |
| Hardware profiles | System > Hardware |  | greyed out |
| Driver Signing Options | System > Hardware | package signatures, Secure Boot | greyed out |
| UPS | Power Options > UPS | package nut, not installed | yes |
| Domain, remote shutdown | System > Network Identification |  | yes |
| System journal | Event Viewer | journalctl | yes |
| Log size and age | Event Viewer > Properties | journald.conf.d | yes |
| Services (systemd) | Services | systemctl | yes |
| Password rules (login.defs) | Local Security Policy > Password Policy | /etc/login.defs | yes |
| Lockout after wrong passwords (faillock) | Local Security Policy > Account Lockout Policy | not switched on | yes |
| Who may do what (polkit) | Local Security Policy > User Rights Assignment | polkit | yes |
| Trusted certificates | certmgr.msc; Internet Options | ca-certificates | yes |
| Compressed memory (zram) | Task Manager, System Information: Page File | zram0 | yes |
| TRIM of the SSD | Disk Defragmenter | fstrim.timer weekly | yes |
| Search index | Computer Management > Indexing Service | plocate | yes |
| Loaded kernel modules | System Information > Software Environment > Drivers | lsmod | yes |
| Statistics over days (sysstat) | Performance > Counter Logs | sysstat collects | no |
| LVM, RAID, encryption of a disk | Disk Management | lvm2, cryptsetup | no |
| SMART state of the disk | message at the screen | UDisks SmartFailing / SmartCriticalWarning, traywatch.py | yes |
| Package file check | File Signature Verification, sfc | package checksums | yes |
| Crash reports (apport) | Dr. Watson | journal | yes |
| Backup (rsync, tar) | Backup | tar.zst | yes |
| Boot loader menu, recovery mode | boot menu, F8 | GRUB | yes |
| Several schedules for one task | Scheduled Tasks > Properties > Schedule | a timer per schedule | yes |
| Advanced Schedule Options: end date, repeat | Scheduled Tasks > Properties > Schedule | systemd timer | yes |
| Rename a task | Scheduled Tasks | unit files | yes |
| Backup: reports | Backup > Tools > Report | files of the last 10 runs | yes |
| Select Months, saving through the sheet | Scheduled Tasks > Properties > Schedule | systemd timer | yes |
| Task Manager: menus by keyboard, letters in the lists | Task Manager | the window itself | yes |
| Restore to another folder | Backup > Restore | tar | yes |
| /report of msinfo32, damaged .nfo | msinfo32 on the command line | text file | yes |
| Backup Wizard and Restore Wizard, all pages, Advanced | ntbackup | tar + zstd, user timers | yes |
| dxdiag: Test DirectDraw (rectangles, box in a window, box on the full screen) | dxdiag, Display | drawing through the X server (dxtest.py) | yes |
| dxdiag: Test Direct3D | dxdiag, Display | OpenGL cube, processor then chip (dxtest.py) | partly |
| dxdiag: Music page, Test DirectMusic | dxdiag, Music | fluidsynth with the GM sound font | yes |
| dxdiag: Network page, Test DirectPlay | dxdiag, Network |  | no |
| msinfo32: Find | Action > Find; toolbar | snap\_sysinfo.py | yes |
| msinfo32: Print | Action > Print; toolbar | mmcprint.py, CUPS | yes |
| Device Manager: Print | View > Print | devpages.py, CUPS | yes |
| Allow system to be shut down without having to log on | Local Security Policy > Security Options | logon screen setting, paneless-admintools-helper | yes |
| Disable CTRL+ALT+DEL requirement | Local Security Policy > Security Options | logon screen setting | yes |
| Menu of one line of a list (event, volume, folder) and of the item in the tree | right click; Action | mmc.py on\_line() | yes |
| Log on to a domain (Log on to:, user@domain, DOMAIN\user) |  |  | yes |
| Log on with cached account information (domain not reachable) |  |  | yes |
| Password of a domain account: expiry reminder, change, must change at next logon |  |  | yes |
| Computer Locked, Windows Security and Task Manager with a domain user |  |  | yes |
| Group Policy of the domain |  |  | partly |
| Local Security Policy: Import Policy, Export Policy |  |  | yes |
| Backup report never replaces another file |  |  | yes |
| Event Viewer, Find over the whole log |  |  | yes |
| Scheduled Tasks, run without anyone logged on |  |  | yes |
| Scheduled Tasks, Wake the computer to run this task |  |  | partly |
| Policies typed into Registry Editor |  |  | yes |
| Policies: Start menu, taskbar, desktop, Explorer, Control Panel, System, Windows Update, Offline Files, Task Scheduler, printers |  |  | yes |
| Policies: RestrictRun, DisallowRun |  |  | yes |
| Policies: screen saver, its password and its time |  |  | yes |
| Scripts (Logon/Logoff) |  |  | yes |
| Scripts (Startup/Shutdown) |  |  | yes |
| New Task Wizard and New Taskpad View Wizard by keyboard |  |  | yes |
| Services: only the services Windows 2000 names, each a real one |  |  | yes |

</details>

<a id="shellnet"></a>

## Explorer, network and sharing

<details>
<summary><b>164 functions</b></summary>

| Function | Where | What does the job | Works |
|---|---|---|---|
| Share a folder: Share this folder, name, comment, Apply | folder > Properties > Sharing | Samba, own smb.conf + paneless-share-helper | yes |
| Do not share this folder | folder > Properties > Sharing | helper share-delete | yes |
| User limit: Maximum allowed / Allow N users | Sharing page | max connections | yes |
| Share permissions (Full Control, Change, Read, Allow/Deny) | Sharing > Permissions | Samba share ACL (sharesec) | yes |
| Select Users, Computers, or Groups | Permissions > Add..., Security > Add... | accounts and groups of this computer | yes |
| Caching Settings (offline access) | Sharing > Caching | csc policy of the share | yes |
| New Share / Remove Share (one folder, several names) | Sharing page | second share of the same path | yes |
| Hidden shares (name$) | Sharing page | browseable = no | yes |
| Administrative shares C$, ADMIN$ |  |  | not possible |
| Hand under a shared folder | Explorer, all views | overlay from shares.json | yes |
| Sharing... in the menu of a folder, drive, tree | context menu | opens Properties on its Sharing page | yes |
| Shared Folders > Shares (list, Stop Sharing, Properties, New File Share...) | Computer Management | shares.json + helper | yes |
| Shared Folders > Sessions, Close Session | Computer Management | smbstatus/smbcontrol through the helper | yes |
| Shared Folders > Open Files | Computer Management | smbstatus | yes |
| File and Printer Sharing for Microsoft Networks (tick) | LAN Properties | smbd on/off | yes |
| Client for Microsoft Networks, Internet Protocol (ticks) | LAN Properties | libsmbclient, NetworkManager | yes |
| Internet Connection Sharing | LAN Properties > Sharing | NetworkManager method shared, 192.168.0.1, DHCP, DNS, NAT | yes |
| Internet Connection Sharing > Settings... (applications, services) |  | port forwards | yes |
| Security page: users and rights of a file/folder | Properties > Security | POSIX ACL (getfacl, setfacl) | yes |
| Security: Deny | Security page |  | yes |
| Advanced: Access Control Settings, Permissions list | Security > Advanced... | read from the ACL | yes |
| Advanced: Owner | Security > Advanced... > Owner | st\_uid | yes |
| Advanced: Auditing | Security > Advanced... | auditd | yes |
| Advanced Attributes: ready for archiving | Properties > General > Advanced... | user.DOSATTRIB | yes |
| Advanced Attributes: compress |  | btrfs chattr +c | greyed out |
| Advanced Attributes: encrypt (EFS) |  |  | yes |
| Drive Properties > General: label, space, Disk Cleanup | My Computer > drive > Properties | UDisks SetLabel | yes |
| Drive Properties > Tools > Check Now | Tools | UDisks Check/Repair | yes |
| Drive Properties > Tools > Backup Now, Defragment Now | Tools | Backup, Disk Defragmenter | yes |
| Drive Properties > Hardware | Hardware | lsblk, /sys state | yes |
| Drive Properties > Quota | Quota |  | yes |
| \\server\share typed in the Address bar, with password question | Explorer | GVfs SMB | yes |
| \\server: list of its shares, open one | Explorer | GVfs smb-browse | yes |
| Map Network Drive with letter | Tools menu, My Computer | GVfs mount + letter | yes |
| Map Network Drive: Reconnect at logon, different user name |  | mapped-drives.json at logon | yes |
| Entire Network | My Network Places | GVfs network:// (DNS-SD) | yes |
| Computers Near Me | My Network Places | same, only computers with shares | yes |
| Workgroup change | System > Network Identification > Properties | Samba workgroup | yes |
| Join a domain, Network ID wizard |  |  | yes |
| Desktop folder: Sharing... | right click on a desktop folder | paneless-deskmenu, opens Properties on Sharing | yes |
| Drive: Rename (menu, File menu, F2) | My Computer | UDisks SetLabel | yes |
| Drive menus: Open, Explore, Search, Sharing, Format, Eject, Disconnect, Create Shortcut, Properties | My Computer | UDisks, GVfs | yes |
| Drive dragged to the desktop makes a shortcut | My Computer | .desktop link | yes |
| Create Shortcut, Rename, Delete, Cut, Copy, Paste, Send To, Undo | Explorer | GIO | yes |
| Drag and drop between folders and drives (copy, move, menu) | Explorer | GIO | yes |
| Context menus of My Network Places, Recycle Bin, My Computer, shortcut, desktop | desktop | paneless-deskmenu, Explorer | yes |
| Context menu key and Shift+F10 at the selected item | Explorer | Explorer | yes |
| Customize This Folder: background picture and colours of the names | View menu, menu of the background | desktop.ini and Folder Settings of the folder itself | yes |
| Customize This Folder: folder comment |  | InfoTip in desktop.ini | yes |
| Customize This Folder: HTML template |  |  | greyed out |
| Remove customizations |  |  | yes |
| Explorer views: Large Icons, Details; Choose Columns | View menu | Explorer | yes |
| Explorer views: Small Icons, List, Thumbnails | View menu | Explorer, tumbler | yes |
| Free icon positions, Auto Arrange off | View > Arrange Icons | Explorer (places.py) | yes |
| Toolbar Customize, Links, Radio, Tip of the Day | View > Toolbars, Explorer Bar |  | partly |
| Work Offline | File menu |  | yes |
| History bar | View > Explorer Bar > History | Explorer history | yes |
| Open With, Always use this program | context menu | GIO content types | yes |
| File types: associate, modify | Folder Options > File Types | GIO (filetypes.py) | yes |
| Properties of a file: General, Security, Summary | Explorer | GIO, ACL | yes |
| Properties: Version page | program files |  | yes |
| Properties of several items together | Explorer | Explorer | yes |
| Read-only, Hidden | Properties > General | mode, .hidden | yes |
| Display hidden files and folders | Folder Options > View | Explorer | yes |
| Open each folder in its own window; single click | Folder Options | Explorer | yes |
| Full path in title and Address bar | Folder Options > View | Explorer | yes |
| Pop-up descriptions | Folder Options > View | Explorer | yes |
| Compressed files in another colour | Folder Options > View |  | greyed out |
| Active Desktop on/off, Web content on the desktop | Display Properties > Web |  | yes |
| Recycle Bin: delete, restore, Restore All, drag out | desktop | GVfs trash | yes |
| Recycle Bin: empty | desktop | GVfs trash | yes |
| Recycle Bin: do not move files, remove at once | Recycle Bin > Properties | Explorer | yes |
| Recycle Bin: no delete confirmation | Recycle Bin > Properties | Explorer | yes |
| Recycle Bin: maximum size | Recycle Bin > Properties | setting only | greyed out |
| Search: files and folders (name, text, date, type, size), Stop | Search | Explorer (searchbar.py) + search.py | yes |
| Search: computers | Search > Computers; My Network Places > Search for Computers | GVfs network, avahi, port 445 of the typed name | yes |
| Search: people | Search > People | Find People box | yes |
| Search: Internet | Search bar > Internet | opens the search page in the browser | yes |
| Save a search | File > Save Search |  | yes |
| Entire Network > Directory (Active Directory) | My Network Places |  | no |
| Add Network Place wizard | My Network Places | places file, GVfs | yes |
| Web folders | Add Network Place | GVfs dav | yes |
| Lost network drive | My Computer | Restoring Network Connections message | yes |
| Disconnect Network Drive | Tools menu | GVfs unmount | yes |
| Offline Files: Make Available Offline | File menu |  | yes |
| Synchronize | Tools menu | mobsync window | yes |
| My Briefcase | New menu, desktop |  | yes |
| Local Area Connection: status, disable, enable | Network and Dial-up Connections | NetworkManager | yes |
| TCP/IP: address, gateway, DNS, metric | LAN Properties > TCP/IP | netplan, NetworkManager | yes |
| TCP/IP Advanced: WINS, LMHOSTS, NetBIOS, IPSec, filtering, parent suffixes | TCP/IP > Advanced |  | partly |
| Install / Uninstall a network component | LAN Properties |  | greyed out |
| Network Connection Wizard: Internet (PPPoE) | Make New Connection | NetworkManager pppoe | yes |
| Network Connection Wizard: VPN (PPTP, OpenVPN) | Make New Connection | NetworkManager plugins | yes |
| Network Connection Wizard: direct cable | Make New Connection | NetworkManager shared cable | partly |
| Network Connection Wizard: dial-up by modem or ISDN | Make New Connection | ppp, ModemManager | partly |
| Accept incoming connections | Make New Connection |  | yes |
| VPN by L2TP/IPSec | VPN Properties |  | no |
| X.25, SLIP, IPX, NetBEUI, AppleTalk, logon scripts, callback | dial-up pages |  | not possible |
| Dial-up Preferences, autodial, Operator-Assisted Dialing, Advanced Settings (bindings) | Advanced menu |  | greyed out |
| Wireless: list, connect, wrong key asks again | Wireless Network Connection | NetworkManager | yes |
| Smart card or other certificate (802.1X, PEAP) | Wireless, Enter Credentials | NetworkManager 802-1x | yes |
| 802.1X with own certificate (EAP-TLS) | connection > Advanced | nm-connection-editor | yes |
| Computer name | System > Network Identification > Properties | hostnamectl | yes |
| DNS suffix of the computer | Network Identification > Properties > More... |  | yes |
| User profiles: copy, delete, roaming | System > User Profiles | the same | yes |
| Client Service for NetWare (18 pages) | Control Panel |  | not possible |
| Log on, Log Off, all programs end | Start > Log Off | lightdm, logind | yes |
| Change Password | Ctrl+Alt+Del | PAM, Samba account together | yes |
| Change a user's password by an administrator | Users and Passwords, Local Users and Groups | chpasswd, Samba | yes |
| Lock Computer, unlock | Ctrl+Alt+Del | the project's lock window | yes |
| Unlock by an administrator logs the other user off | Computer Locked | second session | yes |
| Users: add, delete, rename, disable, groups | Local Users and Groups | accounts | yes |
| Disabled account and network access | Local Users and Groups | Samba account disabled too | yes |
| Locked account after wrong passwords | Local Security Policy > Account Lockout Policy | shown read-only | yes |
| Limited user: other profiles closed, sharing needs an administrator | Explorer | modes, polkit | yes |
| Roaming, mandatory profile, logon script, home folder on a server | Local Users and Groups > Profile |  | partly |
| Require Ctrl+Alt+Del, logon without password | Users and Passwords | greeter, accounts | yes |
| Run as... | menu of a program | su (runas.py) | yes |
| Autorun of a CD | insert CD | Explorer (discs.py) | partly |
| Create a peer-to-peer network, small network overview |  | the rows above together | yes |
| Files over SSH (sftp://) | Address bar; Add Network Place | GVfs sftp in our Explorer | yes |
| FTP | Address bar; Start > Run; Add Network Place | GVfs ftp in our Explorer | yes |
| WebDAV | Add Network Place (Web folder), Map Network Drive | GVfs dav | yes |
| NFS | Address bar nfs:// | GVfs nfs | not tested |
| Windows shares | Address bar, My Network Places, Map Network Drive | GVfs smb | yes |
| Computers that announce themselves (avahi) | My Network Places > Entire Network, Computers Near Me | GVfs dns-sd | yes |
| Phones and cameras (MTP, PTP) | My Computer | GVfs mtp, gphoto2 | not tested |
| Encrypted disk (LUKS) | My Computer, asks for the password | UDisks, cryptsetup | yes |
| BitLocker disk | My Computer | UDisks, cryptsetup bitlk | not tested |
| exFAT disk | My Computer | kernel exfat | yes |
| NTFS disk | My Computer | kernel ntfs3 | yes |
| btrfs disk | My Computer | UDisks, kernel | yes |
| Format FAT32, exFAT, NTFS | drive > Format | UDisks | yes |
| Disk label | drive > Rename, Properties | UDisks | yes |
| Archives (zip, 7z, tar) | double click opens the archive program | engrampa | yes |
| Trash | Recycle Bin | GVfs trash | yes |
| Firewall (ufw) | no window: Windows 2000 had no firewall page | ufw, inactive as shipped | no |
| Share a connection (NetworkManager shared) | LAN Properties > Sharing | NetworkManager | yes |
| Wireless | Wireless Network Connection | NetworkManager | yes |
| Mobile broadband | Network and Dial-up Connections | ModemManager | not tested |
| WireGuard |  | NetworkManager | no |
| Hotspot (own wireless network) |  | NetworkManager | yes |
| Access rights (ACL) | Security page | acl | yes |
| Several users logged on at once | Computer Locked > other user | logind, lightdm | yes |
| Thumbnails | View > Thumbnails | Explorer, tumbler | yes |
| Desktop search index | Indexing Service |  | greyed out |
| Folder > Properties: Sharing and Security pages | Explorer | sharing.py | yes |
| Phones and cameras (MTP) | My Computer | GVfs mtp in our Explorer | yes |
| Single sign-on to shares of the domain (Kerberos) |  |  | yes |
| Printer of the domain (\\server\printer) without a password |  |  | yes |
| VPN by L2TP/IPSec: certificate for a dialled connection |  |  | no |
| Accept incoming connections: modem and callback |  |  | greyed out |
| Accept incoming connections: PPTP callers |  |  | no |
| Network Connection Wizard: VPN (WireGuard) |  |  | yes |
| EFS: recovery agent (Local Security Policy, Encrypted Data Recovery Agents) |  |  | yes |
| EFS: password change by the user, by an administrator, automatic logon |  |  | yes |
| EFS: copy, move, stick, Backup, shares, Wine |  |  | yes |
| Quota Entries, New Quota Entry, Quota Settings |  |  | yes |
| Quota: user reaches the limit |  |  | yes |
| Internet Explorer toolbar by right click: Standard Buttons, Address Bar, Links, Customize |  |  | yes |
| TCP/IP filtering (Permit Only TCP ports, UDP ports, IP protocols) |  |  | yes |
| VPN TCP/IP Advanced: Use default gateway on remote network, header compression, DNS |  |  | yes |
| this computer in the network folder of newer Windows |  |  | yes |
| Network card > Configure: Properties with Advanced page |  |  | yes |

</details>

<a id="programs"></a>

## Programs and accessories

<details>
<summary><b>376 functions</b></summary>

| Function | Where | What does the job | Works |
|---|---|---|---|
| Start menu: names, order and folders of a fresh Windows 2000 Professional | Start > Programs | paneless-startmenu | yes |
| Start menu: Accessibility Wizard | Accessories > Accessibility | paneless-cpl2 accwiz | yes |
| Start menu: Fax, NetMeeting, Phone Dialer | Accessories > Communications |  | yes |
| Start menu: Pinball | Accessories > Games | games installer (3D Pinball decompilation needs the owner's file) | partly |
| Run: names of the CD's windowed programs | Start > Run | programs.txt | yes |
| Notepad: edit, find, replace, go to, wrap, font | Notepad | GTK replica | yes |
| Notepad: page setup, header and footer, print | File | CUPS | yes |
| Notepad: ANSI, Unicode, big endian, UTF-8 | Save As | replica | yes |
| Notepad: .LOG, Time/Date | Edit | replica | yes |
| Notepad: all menus as on the CD | menu bar | replica | yes |
| WordPad: create, open, save (RTF, text, Word) | File | replica, LibreOffice for .doc | yes |
| WordPad: font, paragraph, tabs, bullets, date | Format, Insert | replica | yes |
| WordPad: print, preview, page setup | File | CUPS | yes |
| WordPad: embed or link an object | Insert > Object | picture objects only | yes |
| WordPad: Links, Object Properties | Edit |  | greyed out |
| WordPad: all menus as on the CD | menu bar | replica | yes |
| Paint: 16 tools, colours, flip, stretch, attributes, zoom, grid | Paint | replica | yes |
| Paint: open and save .bmp 1/4/8/24, .gif, .jpg, .png | File | replica | yes |
| Paint: use as desktop background | File > Set As Wallpaper | xfconf | yes |
| Paint: print, preview | File | CUPS | yes |
| Calculator: standard, scientific, number systems, memory, digit grouping | Calculator | replica | yes |
| Calculator: statistics box | Sta | replica | yes |
| Character Map: select, copy, advanced view, search by name | Character Map | replica | yes |
| Character Map: group by, CJK by sound | Advanced view |  | yes |
| Private Character Editor: draw characters, link to a font | Run: eudcedit |  | yes |
| Imaging: open, zoom, fit, pan, full screen | Imaging | own program (Pillow), was Ristretto | yes |
| Imaging: documents of several pages, thumbnails, go to, insert, append, delete, rotate | Page, View | own program | yes |
| Imaging: annotations (line, freehand, highlighter, rectangles, text, note, stamps) | Annotation | own program, original TIFF tag 32932 | yes |
| Imaging: image stamps, text from file | Annotation | own program | yes |
| Imaging: new document, page size, colour, compression, resolution | File > New | Pillow, libtiff | yes |
| Imaging: scan, preview, area, reacquire, scan options | File > Acquire Image | SANE | yes |
| Imaging: print with its annotations, Image Options | File > Print | GTK print, CUPS | yes |
| Imaging: color management | File |  | greyed out |
| Imaging: send | File > Send | xdg-email, Outlook Express | yes |
| Imaging: preview by double click | Explorer | the same program | yes |
| Sound Recorder: record, play, insert, mix, delete, undo | Sound Recorder | GStreamer, PipeWire | yes |
| Sound Recorder: volume, speed, echo, reverse, format | Effects, Properties | replica | yes |
| Sound Recorder: put a sound into a document | Edit > Copy |  | yes |
| Volume Control: play, record, voice, mute, balance, devices | Volume Control | PipeWire | yes |
| Volume Control: bass and treble | Advanced Controls |  | greyed out |
| CD Player: play, tracks, random, intro, playlists, titles | CD Player | GStreamer cdda | partly |
| CD Player: download track information | Internet | the service is gone | greyed out |
| DVD Player: play, chapters, menus, languages, subtitles | dvdplay | Parole | partly |
| DVD Player: ratings password | Options |  | no |
| Media Player 6.4: sound and video files, playlists | Windows Media Player | GStreamer | yes |
| Media Player 6.4: menus as on the CD | menu bar | replica | yes |
| Media Player: MIDI | open .mid | fluidsynth (in the image) | yes |
| mplay32 | Run: mplay32 | opens Media Player | yes |
| Address Book: contacts, groups, folders, find, import, export, print | Address Book | Thunderbird address book | yes |
| Address Book: open it alone | Accessories > Address Book; Run: wab | thunderbird -addressbook + 62-wabstart | yes |
| Address Book: identities, directory services | Tools, File | LDAP books; one identity | partly |
| Search For People | Start > Search | Find People box | yes |
| Outlook Express: menus and 19 windows | Outlook Express | Thunderbird | yes |
| Outlook Express: mail account wizard | first start | Thunderbird | yes |
| Internet Explorer: menus | Internet Explorer | Firefox | yes |
| Internet Explorer: File > Page Setup | File | Firefox print settings | yes |
| Internet Explorer: Source | View | Notepad | yes |
| Internet Explorer: Work Offline | File | Firefox | yes |
| Internet Explorer: Synchronize, Show Related Links, Tip of the Day | Tools, View |  | partly |
| Internet Explorer: Organize Favorites, Import and Export | Favorites, File | Firefox | yes |
| Internet Explorer: Content Advisor, Profile Assistant | Internet Options > Content |  | partly |
| Internet Explorer: proxy, security zones, cache, AutoComplete | Internet Options | Firefox settings | yes |
| HyperTerminal: serial line, TCP/IP, files both ways, capture | HyperTerminal | own program | yes |
| HyperTerminal: phone calls, wait for a call | Call | needs a modem | yes |
| Phone Dialer: phone and Internet calls, speed dial, log | dialer |  | partly |
| Fax: send, receive, queue, status, cover pages | Printers > Fax; Fax folder |  | yes |
| NetMeeting: calls, video, chat, whiteboard, sharing | conf |  | yes |
| Internet Connection Wizard: proxy, script, automatic discovery, exceptions | Communications > Internet Connection Wizard | Firefox settings | yes |
| Internet Connection Wizard: mail account | last pages | Outlook Express's own wizard | yes |
| Internet Connection Wizard: sign up, transfer an account | first page | Microsoft's referral service is closed; modem | greyed out |
| Internet Connection Wizard: phone line | second page | Network Connection Wizard, only with a mobile modem | yes |
| Network and Dial-up Connections and its wizard | Communications | NetworkManager | yes |
| ClipBook Viewer: show, clear, save, open the Clipboard | Run: clipbrd | desktop clipboard | yes |
| ClipBook Viewer: Local ClipBook, contents, thumbnails, full page | Run: clipbrd | own pages in the user's folder | yes |
| ClipBook Viewer: share, connect, permissions, auditing, owner | File, Security | NetDDE | not possible |
| Chat | Run: winchat | NetDDE | not possible |
| Object Packager | Run: packager | OLE | yes |
| Scraps: drag text to the desktop | drag |  | yes |
| My Briefcase: create, update files | New > Briefcase |  | yes |
| Synchronize | Accessories > Synchronize | Offline Files are not there | yes |
| Windows Update: scan, choose, install, history | Start > Windows Update | apt | yes |
| Help: Contents, Index, Search, Favorites, Options, Print | Start > Help | own viewer, own texts | yes |
| Help: files of old programs (.chm, .hlp) | double click | Wine | yes |
| Solitaire: deal, options, scoring | Games | replica | yes |
| FreeCell: deals, statistics, undo, options | Games | replica | yes |
| FreeCell: Ctrl+Shift+F10 | hidden key | replica | yes |
| FreeCell: games -1 and -2 | Select Game | replica | yes |
| Minesweeper: levels, custom, marks, times | Games | replica | yes |
| Minesweeper: xyzzy | hidden | replica | yes |
| Games: menus as on the CD | menu bars | replicas | yes |
| Screen savers: 3D FlowerBox, Flying Objects, Maze, Pipes, Text | Display > Screen Saver | own OpenGL programs | yes |
| Screen savers: Beziers, Blank, Logon, Marquee, Mystify, Starfield | Display > Screen Saver | own programs | yes |
| Screen saver: Channel | Display > Screen Saver | Active Channels are gone | not possible |
| Windows Script Host: wscript, cscript | Run, Open With | Wine | yes |
| HTML applications (.hta) | Run: mshta | Wine | no |
| Registry files (.reg) | double click | registry of the Windows programs (Wine) | yes |
| IExpress | Run: iexpress |  | yes |
| Program Manager | Run: progman | Wine's | yes |
| winver | Run: winver | own | yes |
| System Configuration Editor | Run: sysedit | WIN.INI, SYSTEM.INI, AUTOEXEC.BAT, CONFIG.SYS of the Windows programs (Wine) | yes |
| Message boxes: Y, N, R, A, I answer | every question | common.py | yes |
| Word: menus, about 45 windows | Microsoft Word | LibreOffice Writer | yes |
| Excel: menus, about 32 windows | Microsoft Excel | LibreOffice Calc | yes |
| PowerPoint: menus, about 40 windows | Microsoft PowerPoint | LibreOffice Impress | yes |
| Office: Print, Options | File, Tools | LibreOffice | yes |
| Office: Mail Merge, Add-Ins, Theme | Tools, Format | LibreOffice without Base | greyed out |
| Text: txt log md json | double click | paneless-notepad (was Mousepad) | yes |
| Text: ini inf | double click | paneless-notepad | yes |
| Scripts: vbs js cmd bat | double click | Notepad for vbs and js, Wine for bat and cmd | yes |
| Tables: csv xls xlsx ods | double click | LibreOffice Calc | yes |
| Documents: rtf doc docx dot odt | double click | LibreOffice Writer | yes |
| Slides: ppt pptx pps odp | double click | LibreOffice Impress | yes |
| Documents: pdf ps epub djvu | double click | Document Viewer (Atril) | yes |
| Web pages: htm html url | double click | Firefox | yes |
| XML files | double click | Firefox | yes |
| Web archives: mht mhtml | double click | paneless-mht unpacks for Firefox | yes |
| Pictures: jpg png gif tif ico webp svg | double click | Imaging | yes |
| Pictures: bmp | double click | Paint | yes |
| Pictures: psd wmf emf pcx heic, camera raw | double click | Imaging | yes |
| Pictures: xcf | double click |  | yes |
| Sound: wav mp3 mid | double click | GStreamer | yes |
| Sound: wma ogg flac m4a aif, m3u pls | double click | GStreamer | yes |
| Video: mkv mp4 | double click | GStreamer | yes |
| Video: avi mpg mov wmv webm | double click | GStreamer | yes |
| Archives: zip tgz | double click | Engrampa | yes |
| Archives: rar 7z tar gz cab iso | double click | Engrampa | yes |
| Programs: exe msi lnk | double click | Wine | yes |
| Packages: deb appimage | double click | paneless-pkgsetup | yes |
| Fonts: ttf | double click | paneless-fontview | yes |
| Fonts: otf | double click | paneless-fontview | yes |
| Mail: eml | double click | Thunderbird | yes |
| Business cards: vcf | double click | 62-wabstart | yes |
| Calendars: ics | double click | Outlook Express, import page | yes |
| Certificates: cer crt p7b pfx | double click | paneless-cpl2 certificate | yes |
| Certificate revocation lists: crl | double click | gcr-viewer | yes |
| Help files: chm hlp | double click | Wine | yes |
| Registry files: reg | double click | Wine's registry | yes |
| Clipboard files: clp | double click | own program | yes |
| Torrent, mdb, accdb, msg | double click |  | partly |
| Screenshots | Print Screen, Alt+Print Screen | own key handler | yes |
| PDF: read, search, print |  | Atril | yes |
| Scanning | Imaging | Imaging with SANE; Simple Scan hidden | yes |
| Print | every File > Print | CUPS | yes |
| Camera (built in) |  |  | yes |
| Camera or phone over USB: copy pictures | My Computer | GVfs mtp | yes |
| Notes |  | Notepad | yes |
| Installing programs | Add/Remove Programs, Windows Update | apt | yes |
| Clipboard history (Clipman) | clipbrd | own program | yes |
| Mousepad, Ristretto, Parole, Atril's look | their Windows counterparts | replaced or hidden | yes |
| mate-calc, gucharmap, onboard | Calculator, Character Map, On-Screen Keyboard | own programs, Onboard | yes |
| Thunar, bulk rename, Catfish, Appfinder | Explorer, Search, Run | own programs | yes |
| Xfce settings (display, keyboard, mouse, appearance, power, session, accessibility) | Control Panel | own pages | yes |
| Xfce Terminal, xterm | Command Prompt | paneless-cmd | yes |
| Task manager, disks, baobab, users-admin, time-admin, printers | Task Manager, Disk Management, Control Panel | own programs | yes |
| Gigolo (network places) | My Network Places | own | yes |
| Blueman |  | own page | yes |
| firmware-updater, snap-store, software-properties, update-manager, synaptic | Windows Update | hidden | yes |
| Accessibility Wizard: settings file .acw | Save Settings to File; double click | paneless-round10.xml, paneless-accwiz.desktop | yes |
| Mouse: pointer schemes Windows Standard (large, extra large), Windows Black | Mouse > Pointers | pointer themes made from the CD cursors | yes |
| Large icons with large fonts: names on the desktop | Accessibility Wizard, Appearance | xfdesktop | yes |
| Private Character Editor: draw, select, flip, copy, reference | Run: eudcedit | w2k/eudcedit.py writes a TrueType file | yes |
| Private Character Editor: link to all or to selected fonts | File > Font Links | ~/.local/share/fonts/\*.TTE + a fontconfig rule | yes |
| Address Book: Send Mail | Tools > Action | compose window | yes |
| Address Book: menu texts written twice | menus | addr.mjs | yes |
| Scraps: drag or paste text on the desktop | drag, Paste | paneless-scrap, module in xfdesktop | yes |
| Scraps: into folders | drag, Ctrl+V | explorer/ scraps.py | yes |
| Scraps: open | double click | WordPad | yes |
| Paste Shortcut with text on the Clipboard | desktop and Explorer menus | fileops, deskmenu module | yes |
| WordPad: drag selected text with its format | drag | wordpad.py | yes |
| C:\AUTOEXEC.BAT: SET and PATH | Windows programs | paneless-wine | yes |
| Game icons: Heroes III | Games | games/icons/homm3.png | yes |
| Game icons: Warcraft II | Games | games/icons/warcraft2.png | yes |
| Game icons: Civilization II | Games | present stand-in | no |
| Icons and type names of .vcf, .mht, .shs | Explorer | Win2K icon theme, shellns.py | yes |
| Set Program Access and Defaults | Add/Remove Programs, fourth button | GIO default programs of the user (progdefaults.py) | partly |
| Office: Customize, a command dropped at a place inside an open menu (black line) |  |  | yes |
| Office: Customize, a new toolbar floats beside the window and docks by dragging |  |  | yes |
| Office: Customize, Change Button Image with 42 pictures |  |  | yes |
| Office: letters in a menu opened with the mouse |  |  | yes |
| Word: right-click menu of a link and of a list |  |  | yes |
| Excel: right-click menus inside an opened chart |  |  | yes |
| Excel: Chart Options, Chart Location |  |  | yes |
| Excel: Chart Window, Sized with Window; Assign Macro on a chart |  |  | greyed out |
| Office: height of the status bars and of the sheet tabs |  |  | yes |
| Office: status bar of the empty window |  |  | yes |
| Word: Word Count |  |  | yes |
| Word: Break |  |  | yes |
| Word: Insert Table |  |  | yes |
| Word: Page Numbers |  |  | yes |
| Word: Date and Time |  |  | yes |
| Word: Find and Replace |  |  | yes |
| Word: Go To |  |  | yes |
| Word: Font |  |  | yes |
| Word: Paragraph |  |  | yes |
| Word: Tabs |  |  | yes |
| Word: Page Setup |  |  | yes |
| Excel: Sort, Sort Warning, Sort Options |  |  | yes |
| Word: Symbol; Excel: Format Cells, Page Setup in Office 2000's layout |  |  | partly |
| NetMeeting: Remote Desktop Sharing |  |  | yes |
| NetMeeting: safety against a hostile caller |  |  | yes |
| Self-extracting packages of IExpress run by double click |  |  | yes |
| Word: Columns |  |  | yes |
| Word: Symbol (both pages) |  |  | yes |
| Word: Borders and Shading (3 pages, Options) |  |  | yes |
| Word: Style, New, Modify |  |  | yes |
| Word: Bullets and Numbering (3 pages, Customize) |  |  | yes |
| Word: Drop Cap |  |  | yes |
| Word: Table Properties (4 pages), Table Options |  |  | yes |
| Word: Footnote and Endnote, Note Options |  |  | yes |
| Word: Bookmark |  |  | yes |
| Word: Caption, New Label, Numbering |  |  | yes |
| Word: Index and Tables, Contents Options, Mark Index Entry |  |  | yes |
| Word: Cross-reference |  |  | yes |
| Word: Envelopes and Labels, their Options, Details |  |  | yes |
| Word: Change Case |  |  | yes |
| Word: Background |  |  | yes |
| Word: File menu: Page Setup and Recent Documents |  |  | yes |
| Word: View buttons at the scroll bar |  |  | no |
| PowerPoint: Format > Font |  |  | yes |
| PowerPoint: Format > Bullets and Numbering, Bulleted and Numbered |  |  | yes |
| PowerPoint: Bullets > Character (Bullet) and Picture |  |  | yes |
| PowerPoint: Format > Alignment |  |  | yes |
| PowerPoint: Format > Line Spacing |  |  | yes |
| PowerPoint: Format > Change Case |  |  | yes |
| PowerPoint: Format > Replace Fonts |  |  | yes |
| PowerPoint: Format > Slide Layout |  |  | yes |
| PowerPoint: Format > Slide Color Scheme, Standard and Custom |  |  | yes |
| PowerPoint: Format > Background |  |  | yes |
| PowerPoint: Fill Effects, Gradient |  |  | yes |
| PowerPoint: Fill Effects, Texture, Pattern, Picture |  |  | yes |
| PowerPoint: Colors, Standard and Custom |  |  | yes |
| PowerPoint: Format > Apply Design Template |  |  | yes |
| PowerPoint: Format AutoShape / Placeholder / Text Box / Object: Colors and Lines, Size, Position, Text Box, Web |  |  | yes |
| PowerPoint: Format Picture, Picture |  |  | yes |
| PowerPoint: Format Table: Borders, Fill, Text Box |  |  | yes |
| PowerPoint: Insert > Symbol |  |  | yes |
| Excel: Format Cells, Number |  |  | yes |
| Excel: Format Cells, Alignment |  |  | yes |
| Excel: Format Cells, Font |  |  | yes |
| Excel: Format Cells, Border |  |  | yes |
| Excel: Format Cells, Patterns |  |  | yes |
| Excel: Format Cells, Protection |  |  | yes |
| Excel: Format Cells, mixed selection and two ranges |  |  | yes |
| Excel: Page Setup, Page |  |  | yes |
| Excel: Page Setup, Margins |  |  | yes |
| Excel: Page Setup, Header/Footer |  |  | yes |
| Excel: Page Setup, Sheet |  |  | yes |
| Excel: Style, Modify |  |  | yes |
| Excel: Merge Styles |  |  | yes |
| Excel: AutoFormat |  |  | yes |
| Excel: Row Height, Column Width, Standard Width |  |  | yes |
| Excel: these windows on a protected sheet |  |  | yes |
| Excel: High Contrast Black |  |  | partly |
| Office: Zoom (Word, Excel, PowerPoint) |  |  | yes |
| Office: Spelling and Grammar (Word), Spelling (Excel, PowerPoint) |  |  | yes |
| Office: Language (Word, PowerPoint) |  |  | yes |
| Office: AutoCorrect (Word 4 pages, Excel and PowerPoint 1) |  |  | yes |
| Office: Insert/Edit Hyperlink |  |  | yes |
| Office: Object (Word, Excel), Insert Object (PowerPoint) |  |  | yes |
| Office: Picture > From File |  |  | yes |
| Office: Properties (5 pages) |  |  | yes |
| Office: Macros |  |  | yes |
| Office: Paste Special (Word, PowerPoint) |  |  | yes |
| Office: Links (Word, Excel, PowerPoint) |  |  | yes |
| Office: Highlight Changes, Accept or Reject Changes (Word) |  |  | yes |
| Office: Highlight Changes (Excel) |  |  | yes |
| Office: Protect Document, Unprotect (Word) |  |  | yes |
| Office: Compare Documents, Merge (Word, Excel) |  |  | yes |
| Office: Versions (Word) |  |  | greyed out |
| Office: Comments |  |  | yes |
| Office: Menus and boxes inside an opened chart |  |  | partly |
| Office: Status bar |  |  | yes |
| Office: Sheet tabs (Excel) |  |  | yes |
| Office: Button pictures in High Contrast Black |  |  | yes |
| Office: Words, tabs and previews of our boxes in High Contrast Black |  |  | yes |
| Office: Read-only file |  |  | yes |
| Office: Saving on a full disk |  |  | yes |
| Office: An open box of ours after an update |  |  | not tested |
| PowerPoint: Slide Transition |  |  | yes |
| PowerPoint: Custom Animation |  |  | yes |
| PowerPoint: Preset Animation (menu) |  |  | yes |
| PowerPoint: Animation Preview |  |  | yes |
| PowerPoint: Action Settings, Hyperlink to Slide, Hyperlink to URL |  |  | yes |
| PowerPoint: Action Buttons (menu) |  |  | yes |
| PowerPoint: Set Up Show |  |  | yes |
| PowerPoint: Custom Shows, Define Custom Show |  |  | yes |
| PowerPoint: Rehearse Timings, its toolbar and question |  |  | yes |
| PowerPoint: Running show: keys, right-click menu, lower left button |  |  | yes |
| PowerPoint: Slide Navigator, Speaker Notes, Slide Show Help |  |  | yes |
| PowerPoint: Header and Footer (both pages) |  |  | yes |
| PowerPoint: Page Setup |  |  | yes |
| PowerPoint: Date and Time |  |  | yes |
| PowerPoint: Insert Table |  |  | yes |
| PowerPoint: Find, Replace |  |  | yes |
| PowerPoint: Print |  |  | yes |
| PowerPoint: New Slide |  |  | yes |
| PowerPoint: Slide Finder (Slides from Files) |  |  | yes |
| PowerPoint: Slides from Outline |  |  | yes |
| PowerPoint: Movie/Sound from File, question 'play automatically?' |  |  | yes |
| PowerPoint: Insert ClipArt (Clip Art, Movie from Gallery, Sound from Gallery) |  |  | yes |
| PowerPoint: Record Sound |  |  | yes |
| PowerPoint: Send To > Microsoft Word (Write-Up) |  |  | yes |
| PowerPoint: Hide Slide |  |  | yes |
| PowerPoint: Window > Arrange All, Cascade |  |  | yes |
| PowerPoint: Menu bar |  |  | yes |
| PowerPoint: Sounds of the lists (12) |  |  | yes |
| Word: Print Preview |  |  | yes |
| Excel: Print Preview |  |  | yes |
| PowerPoint: no Print Preview |  |  | yes |
| Office: Insert ClipArt in Word |  |  | yes |
| Office: Insert ClipArt in Excel |  |  | yes |
| Office: Insert ClipArt in an opened chart |  |  | yes |
| Office: Import Clips in Word |  |  | yes |
| Office: Equation, menu Insert |  |  | yes |
| Office: Document Map (Word) |  |  | yes |
| Office: Microsoft Word / Excel / PowerPoint Help |  |  | yes |
| Excel: Paste Function, function palette |  |  | yes |
| Excel: Paste Special |  |  | yes |
| Excel: Insert, Delete (cells) |  |  | yes |
| Excel: Go To, Go To Special |  |  | yes |
| Excel: Find, Replace |  |  | yes |
| Excel: Series |  |  | yes |
| Excel: Define, Create, Apply, Paste Name; Label Ranges |  |  | yes |
| Excel: Conditional Formatting, its Format Cells and Delete |  |  | yes |
| Excel: Data Validation (3 pages) |  |  | yes |
| Excel: AutoFilter list, Custom, Top 10 |  |  | yes |
| Excel: Advanced Filter |  |  | yes |
| Excel: Subtotal |  |  | yes |
| Excel: Goal Seek, Goal Seek Status |  |  | yes |
| Excel: Consolidate |  |  | yes |
| Excel: Convert Text to Columns (3 steps) |  |  | yes |
| Excel: Protect and Unprotect Sheet, Workbook; Confirm Password |  |  | yes |
| Excel: Move or Copy |  |  | yes |
| Excel: Clear > All, Insert > Worksheet, Backspace, column width of new sheets, =Sheet2!A1 |  |  | yes |
| Excel: Zoom box of the Standard toolbar |  |  | yes |
| Excel: Chart Wizard (4 steps), Chart Type, Source Data |  |  | yes |
| Excel: Format Axis, Gridlines, Data Series, Data Point, Legend, Titles, Chart Area, Plot Area |  |  | yes |
| Excel: Chart > Add Data |  |  | yes |
| Excel: Chart > Add Trendline (Type, Options) |  |  | yes |
| Excel: Chart > 3-D View |  |  | yes |
| Excel: X Error Bars page of a scatter or bubble chart |  |  | yes |
| Outlook Express, daily security update |  |  | yes |
| Internet Explorer: Text Size |  |  | yes |
| Internet Explorer: title during Refresh |  |  | yes |
| Internet Explorer: Send > Page By E-mail, Mail and News > Send Page |  |  | yes |
| Internet Explorer: Send > Shortcut to Desktop |  |  | yes |
| Outlook Express: Subscribe, Unsubscribe, Cancel Message, ROT13 |  |  | yes |
| Outlook Express: newsgroup names in full |  |  | yes |
| Outlook Express: troubleshooting logs |  |  | yes |
| Outlook Express: news: and mailto: links |  |  | yes |
| Outlook Express: meeting invitations |  |  | partly |
| Outlook Express: connection lost while sending |  |  | yes |
| On-Screen Keyboard: File and Help menu |  |  | yes |
| On-Screen Keyboard: Keyboard menu |  |  | yes |
| On-Screen Keyboard: Always on Top, Use Click Sound, Font |  |  | yes |
| On-Screen Keyboard: Typing Mode |  |  | yes |
| On-Screen Keyboard: joystick selects |  |  | partly |
| Names of drawn controls for screen readers |  |  | yes |
| Internet Explorer: a page's permission question stays with its window |  |  | yes |
| Internet Explorer: look of the permission question, X in its caption |  |  | yes |
| Internet Explorer: alert, confirm, prompt, leave page, sign-in box |  |  | yes |
| Internet Explorer: film and sound controls as in Windows Media Player |  |  | yes |
| Document Viewer: title, icon, toolbar, tabs, message boxes |  |  | yes |
| Archive Manager: message boxes, toolbar, password |  |  | yes |
| Document Scanner: every page and window |  |  | yes |
| CD Writing (xfburn) |  |  | not tested |
| Outlook Express: a calendar file opens an import wizard |  |  | yes |
| Internet Explorer: date, time and date-and-time fields with calendar |  |  | yes |
| Internet Explorer: month and week fields |  |  | partly |
| Internet Explorer: color field |  |  | yes |
| Internet Explorer: page of a crashed Web page |  |  | yes |
| Outlook Express: reminder window |  |  | yes |
| Outlook Express: Import, Other programs and backups; Mail and News Account Settings |  |  | yes |
| Outlook Express: Internet Accounts, Import and Export |  |  | yes |
| Address Book: import a text file (CSV) with Change Mapping |  |  | yes |
| Outlook Express: start guard |  |  | yes |

</details>

<a id="cmdline"></a>

## Command Prompt

<details>
<summary><b>130 functions</b></summary>

| Function | Where | What does the job | Works |
|---|---|---|---|
| System menu (click on the icon): Restore ... Close, Edit, Defaults, Properties | Command Prompt window, console window | paneless-console | yes |
| System menu by Alt+Space | Command Prompt window, console window | marco +paneless11 (1013) and paneless-console | yes |
| Edit > Mark, by mouse and Shift+arrows, title "Mark ..." | Command Prompt window, console window | paneless-console | yes |
| Edit > Copy (Enter) | Command Prompt window, console window | clipboard | yes |
| Edit > Paste | Command Prompt window, console window | clipboard | yes |
| Edit > Select All, title "Select ..." | Command Prompt window, console window | paneless-console | yes |
| Edit > Scroll | Command Prompt window, console window | paneless-console | yes |
| Edit > Find... | Command Prompt window, console window | paneless-console | yes |
| QuickEdit: drag marks, right button copies, right button pastes | Command Prompt window, console window | paneless-console | yes |
| Properties: Options, Font, Layout, Colors | Command Prompt window, console window | paneless-console | yes |
| Defaults | Command Prompt window, console window | paneless-console | yes |
| Full screen: Alt+Enter both ways, Options > Full Screen | Command Prompt window, console window | paneless-console | yes |
| F7 list, F9, F8, F2, F4, F3, Esc, Up, Home | Command Prompt window, console window | cmdlang line editor | yes |
| Tab completion, names with spaces get quotation marks | Command Prompt window, console window | cmdlang | yes |
| Drag a file into the window | Command Prompt window, console window | paneless-console | yes |
| Ctrl+C ends a program; "Terminate batch job (Y/N)?" with Y and N | Command Prompt window, console window | cmdlang | yes |
| Title and colours: TITLE, COLOR, cmd /t | Command Prompt window, console window | cmdlang, paneless-console | yes |
| dir with /a /b /c /d /l /n /o /p /q /s /t /w /x /4 | Command Prompt, built-in command | cmdlang + wincmd | yes |
| cd, chdir, cd /d, X:, pushd, popd | Command Prompt, built-in command | cmdlang | yes |
| md, rd /s /q, del with switches, ren, move, copy (a+b, /y) | Command Prompt, built-in command | cmdlang | yes |
| type, echo, rem, cls, pause, break, verify, vol, ver, path, prompt | Command Prompt, built-in command | cmdlang | yes |
| date /t, time /t | Command Prompt, built-in command | cmdlang | yes |
| date and time: set the clock | Command Prompt, built-in command | cmdlang through the password question | yes |
| set, set /a (all operators), set /p, %var:a=b%, %var:~n,m%, !var! | Command Prompt, built-in command | cmdlang | yes |
| for: plain, /d, /r, /l, /f with all options, %~ modifiers | Command Prompt, built-in command | cmdlang | yes |
| if: errorlevel, exist, defined, /i, equ ..., cmdextversion, else, not | Command Prompt, built-in command | cmdlang | yes |
| Redirection > >> &lt; 2>&1, pipes, &, &&, two pipes, ( ), ^ | Command Prompt, built-in command | cmdlang | yes |
| assoc, ftype | Command Prompt, built-in command | cmdlang + winnet, table shared with Explorer | yes |
| start (title, /min, /max, /wait, /b, /d) | Command Prompt, built-in command | cmdlang + launcher | yes |
| dpath | Command Prompt, built-in command | cmdlang | yes |
| help, /? of every command | Command Prompt, built-in command | help.txt, usage.txt | yes |
| exit, exit /b, cmd /c /k /q /d /v:on /e:off, command /c | Command Prompt, built-in command | cmdlang | yes |
| cmd /u (Unicode output) | Command Prompt, built-in command | cmdlang | yes |
| cmd /a, AutoRun of the registry | Command Prompt, built-in command | cmdlang | yes |
| doskey: macros, /macros, /history | Command Prompt, built-in command | cmdlang | yes |
| .bat and .cmd started by name, by CALL, by double click | Command Prompt, batch file | cmdlang --run | yes |
| goto, goto :EOF, call :label with recursion, exit /b N, shift, shift /1, %\* %0-%9, %~dpnxf1 | Command Prompt, batch file | cmdlang | yes |
| setlocal, endlocal, enabledelayedexpansion, errorlevel, parentheses | Command Prompt, batch file | cmdlang | yes |
| File names with & $( ) ` % ! ^ are never run | Command Prompt, batch file | cmdlang gives names to programs as they are | yes |
| attrib, xcopy, replace, comp, fc, find, findstr, sort, tree | Command Prompt, console program | wincmd, wintools | yes |
| more: Space, Enter, q | Command Prompt, console program | wincmd | yes |
| ping -n -l -w -i -a -f -v -r -t | Command Prompt, console program | own packets | yes |
| tracert, pathping | Command Prompt, console program | wincmd, wintools | yes |
| ipconfig, /all, /release, /renew, /displaydns, /flushdns | Command Prompt, console program | NetworkManager, resolved | yes |
| ipconfig /registerdns, /showclassid, /setclassid | Command Prompt, console program | texts of Windows | yes |
| netstat all switches | Command Prompt, console program | /proc, ss | yes |
| arp -a -s -d -N | Command Prompt, console program | ip neigh | yes |
| route print, add, delete, change, -p, metric, if | Command Prompt, console program | ip route, NetworkManager | yes |
| nbtstat | Command Prompt, console program | own NetBIOS queries | yes |
| nslookup, also interactive | Command Prompt, console program | own queries | yes |
| netsh interface ip show, dump, help | Command Prompt, console program | NetworkManager | yes |
| netsh interface ip set dns static and dhcp | Command Prompt, console program | NetworkManager | yes |
| netsh interface ip set address, add dns, delete | Command Prompt, console program | NetworkManager | yes |
| ftp (script -s:, get, put, dir) | Command Prompt, console program | own client | yes |
| ftp typed by hand with a password | Command Prompt, console program | own client | yes |
| tftp, finger, lpr, lpq | Command Prompt, console program | own clients | yes |
| rcp, rsh, rexec | Command Prompt, console program | own clients | partly |
| telnet | Command Prompt, console program | own client | yes |
| w32tm -once -test, -s | Command Prompt, console program | timesyncd | yes |
| net use, net view: lists and error texts | Command Prompt, console program | GVfs, drives file of Map Network Drive | yes |
| net use X: \\server\share, then X: in cmd | Command Prompt, console program | GVfs mount as a drive letter | yes |
| net user, add, \*, /active, /fullname, /delete | Command Prompt, console program | password-protected account helper | yes |
| net user /comment /passwordchg /random /times ... | Command Prompt, console program | same helper | partly |
| net localgroup: list, new group, add and remove members, delete | Command Prompt, console program | same helper | yes |
| net accounts | Command Prompt, console program | login.defs | yes |
| net share, session, file, config server | Command Prompt, console program | Samba helper of area shellnet | yes |
| net start, stop, pause, continue | Command Prompt, console program | services | yes |
| net statistics, config workstation, print, time /querysntp, name | Command Prompt, console program | system | yes |
| net name /add, net send | Command Prompt, console program |  | yes |
| net help, helpmsg | Command Prompt, console program | texts | yes |
| at: add, /every, /next, list, id, /delete /yes | Command Prompt, console program | user jobs | yes |
| cacls show, /e /g /r /p /t | Command Prompt, console program | file rights, ACL | yes |
| cipher, compact | Command Prompt, console program | texts, "not supported" | partly |
| chkdsk (read only) | Command Prompt, console program | file system | yes |
| chkdsk /f | Command Prompt, console program | UDisks through diskops.guard() | yes |
| chkntfs | Command Prompt, console program | disk state | partly |
| format /fs:fat /fs:fat32 /fs:ntfs /q /v | Command Prompt, console program | UDisks through diskops.guard() | yes |
| format c:, label c: refused | Command Prompt, console program | diskops.guard() | yes |
| convert | Command Prompt, console program |  | not possible |
| label, vol | Command Prompt, console program | UDisks | yes |
| diskcopy, diskcomp | Command Prompt, console program | UDisks through diskops.guard(), diskettes only | yes |
| recover | Command Prompt | own reader (wintools) | yes |
| subst, mountvol | Command Prompt, console program | letters of this logon, UDisks | yes |
| mode con cols, lines, rate, cp | Command Prompt, console program | paneless-console | yes |
| mode com1, lpt1=com1 | Command Prompt, console program | serial ports | partly |
| print, print /d | Command Prompt, console program | CUPS | yes |
| runas | Command Prompt, console program | password question of the system | yes |
| secedit, gpresult, sfc | Command Prompt, console program | own reports, package check | yes |
| tlist, tlist -t | Command Prompt, console program | /proc with Windows names | yes |
| kill | Command Prompt, console program | kill | yes |
| regsvr32, rundll32, msiexec: messages | Command Prompt, console program | wintools, Wine | yes |
| msiexec /i with a real package | Command Prompt, console program | Wine | yes |
| cscript, wscript | Command Prompt, console program | Wine | yes |
| makecab, expand, extrac32 | Command Prompt, console program | own cabinet code | yes |
| edlin | Command Prompt, console program | own editor | yes |
| debug: D E F H L M N Q R S U W | Command Prompt, console program | own code | yes |
| edit | Command Prompt, console program | Notepad | yes |
| hostname, chcp, diskperf | Command Prompt, console program | system | yes |
| append, fastopen, nlsfunc, setver, share, graftabl, graphics, forcedos, mem, exe2bin | Command Prompt, console program | texts | yes |
| Programs by name, with or without .exe, with path, with %SystemRoot% | Start > Run, name typed | programs.txt | yes |
| Arguments: notepad "C:\...\r&t file.txt", cmd /k ... | Start > Run, name typed | paneless-startmenu | yes |
| Console programs open a window | Start > Run, name typed | cmd /c NAME | yes |
| .msc: devmgmt compmgmt diskmgmt dfrg eventvwr fsmgmt lusrmgr perfmon services; mmc FILE | Start > Run, name typed | consoles | yes |
| certmgr.msc, secpol.msc | Start > Run, name typed | built by area consoles | yes |
| gpedit faxserv ciadv ntmsmgr wmimgmt comexp .msc | Start > Run, name typed | programs.txt | partly |
| .cpl: access hdwwiz inetcpl intl joy main mmsys ncpa powercfg sticpl sysdm telephon timedate appwiz | Start > Run, name typed | control panels | yes |
| desk.cpl | Start > Run, name typed | Display Properties | yes |
| irprops.cpl, odbccp32.cpl, fax.cpl | Start > Run, name typed |  | partly |
| control and its names: mouse keyboard printers fonts desktop color date/time international folders admintools schedtasks netconnections userpasswords2 telephony | Start > Run, name typed | control panels | yes |
| Folders: . .. \ C:\ C: "My Documents" %USERPROFILE% %TEMP% %WINDIR% | Start > Run, name typed | Explorer | yes |
| UNC paths | Start > Run, name typed | GVfs | yes |
| http://, ftp:// | Start > Run, name typed | Internet Explorer | yes |
| www.example.com, mailto: | Start > Run, name typed | Internet Explorer, Outlook Express | yes |
| Wrong names: right error text | Start > Run, name typed | paneless-startmenu | yes |
| dxdiag drwtsn32 sigverif taskman | Start > Run, name typed | built by area consoles | yes |
| wab clipbrd mobsync wscript | Start > Run, name typed | built by area programs | yes |
| accwiz winchat conf dialer progman packager syskey setup | Start > Run, name typed | none when tested | partly |
| The other command shell | type bash in a Command Prompt or in Run | bash | yes |
| Every installed command line tool by its name | Command Prompt | programs of the system | yes |
| Pipes with grep, sed, awk; tar, zip | Command Prompt: findstr, makecab; by name | system tools | yes |
| Jobs with calendar and conditions (timers) | AT, Scheduled Tasks | timers | partly |
| Process tree | tlist -t, Task Manager | /proc | yes |
| net time /setsntp /querysntp |  |  | yes |
| net config server, workstation |  |  | yes |
| reg |  |  | yes |
| start priorities, /min /max /wait |  |  | yes |
| grpconv and other names of Linux programs |  |  | yes |
| drivers\etc and PATH |  |  | yes |
| MS-DOS programs typed, in .BAT, start, start /wait, > &lt; \|, ERRORLEVEL |  |  | yes |
| detection by file header; damaged and too big programs |  |  | yes |

</details>

---

[All pages](README.md)
