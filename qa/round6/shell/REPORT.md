# Round 6, part "shell": what a person sees

Image: final2.iso, live session, 1280x800 at 1x (2x not looked at). 2026-12-22. Pictures are in `shots/`.
Ranks: A = loses data or breaks work, B = anybody would notice, C = only an expert would.

| # | Rank | How to reach it | What happens | Windows 2000 (reference) | Picture | File | Patch |
|---|---|---|---|---|---|---|---|
| 1 | A | Folder window, a file selected, jump to another by typing a capital letter (Shift+A) | All items from the last clicked one to that one are selected; the next Shift+Delete asks to delete "these 7 items". Twice | Goes to one item (from memory) | 41-A0, after: 42-A | explorer/.../views.py | 05 (the project already contained it when I checked) |
| 2 | B | Services, Event Viewer, Device Manager > Help button; Backup > F1 | "systemd .service units", "polkit", "Linux kernel (sysfs, udev...)", "systemd-journal", ".tar.zst" | Windows words | 73-services.msc, 73-eventvwr.msc, 73-devmgmt.msc, 64-ntbackup-help | admintools, systools, toolsreal | 01 |
| 3 | B | Services | First line is "/etc/rc.local Compatibility", then "Breakpoint Before ...", "GNU Bourne-Again SHell." as description | A list of services | 65-services.msc, after: 74-services | admintools/.../systemd.py | 07 |
| 4 | B | Click a desktop icon | The picture turns pale instead of blue | Blue tint, as our own Explorer draws it | 07-sel, after: 10-selc | theme-fixes paneless-fixes.css | 02 |
| 5 | B | Start > Programs > Accessories and its submenus | HyperTerminal, Narrator, CD Player, Address Book, Synchronize, On-Screen Keyboard, Utility Manager show another program's picture | startmenu/refs/toasty-startmenu-cascade.png, appsnew/refs/hypertrm | 04-acc, 05-a11y, after: 72-comm1 | paneless-startmenu | 03 (first three; the other four need pictures paneless-wab, -mobsync, -osk, -utilman from the CD's wab, mobsync, osk, utilman .exe) |
| 6 | B | Taskbar and Start Menu Properties > Advanced | Fonts folder as picture, buttons in a row, no picture beside Clear, label "Start Menu Settings:" | CD explorer.exe dialog 9, icons 107 and 108: program group and full Recycle Bin, buttons in one column | 77-tb2, cd-explorer.exe-9, after: 91-tb | shell2/.../taskbar.py, make_resources.sh | 09 + two pictures, see below |
| 7 | B | Explorer > History button | Nothing at all in a new window; later a small menu of visited folders | History pane on the left | 51-hist0 | explorer.py `_history_bar` | none: needs a new pane. Until then grey it when there is nothing to show |
| 8 | B | Explorer > Search button | Opens a second window | Search pane in the same window (from memory) | 51-search | explorer.py | none |
| 9 | B | Notepad > Format > Font (list) | 16 "MathJax_..." fonts and Ubuntu, Ubuntu Mono, Ubuntu Sans | No such fonts | 75-font, after: 79-font | new fontconfig file | 08 |
| 10 | B | Explorer > View > Toolbars | Ticks of items that are not highlighted are white on grey | Black | 20-tools, after: 71-ticks | paneless-fixes.css | 06 |
| 11 | B | Web view links (Control Panel, My Computer) | Line runs through the feet of the letters | One row below (explorer/refs/gbg-controlpanel.png) | 21-max, after: 31-c | explorer/.../chrome.py | 04 |
| 12 | B | Control Panel | Administrative Tools, Folder Options and Fonts have other pictures; Network and Dial-up Connections has a shortcut arrow | explorer/refs/gbg-controlpanel.png | 31-c | icons/, ncpa.desktop | none |
| 13 | B | Folder window, maximize, close, open again | Opens small again | Opens maximized (from memory) | 42-remax (after) | explorer.py | 05 |
| 14 | C | F1 in Computer Management, Services, Event Viewer, Device Manager, Performance | Nothing | Opens Help (from memory) | - | admintools/mmc.py | none |
| 15 | C | Pointer over a desktop icon | Picture gets brighter | No change (from memory) | - | built into xfdesktop | none |
| 16 | C | Quick Launch | Third icon 19 px after the second, real 23-24 | qa/refs/gbg_desktop_firstrun_win2000pro.png | tb | panel | none |
| 17 | C | Desktop | Icons about 10 px further right and lower | same picture | ic | xfdesktop | none |

Seen once, not explained: after closing an Explorer and a Search window together with `wmctrl -c`, no key worked for two minutes
(no Win+R, no Ctrl+Esc) until I clicked Start; `_NET_ACTIVE_WINDOW` still named the closed window (61-winr). Six tries to repeat it
(two with Alt+F4, one with the same `wmctrl` close, three with the same clicks before it) all worked. May be an artefact of closing by script.

## Patches
`patch -p1` from the project folder. All nine were tried in the test machine, one by one (05 also is what the project already has, plus a later scroll fix);
01-04 and 06-09 apply without errors to the project as of 16:02, and were run together with the project's explorer.py and views.py in a fresh machine at 16:06: Start menu settings, My Computer, menus, Services, desktop icon fine.
Not run in the machine: the help texts of Disk Management, System Information and Performance Logs in 01 (they compile).
09 needs two pictures made from the CD's explorer.exe (icon 107 -> `startmenu-customize.png`, 108 -> `startmenu-clear.png`, both also `@2`);
`shell2/tools/make_resources.sh` takes shell32 icon 39 for the first, which is the Fonts folder. Without them the wrong picture stays and the second place is empty.
08 hides the Ubuntu fonts from every program; `fc-match` of sans, serif, monospace and Tahoma stayed the same. The logon screen and boot screen were not tried with it.
07 leaves out start-up steps that are not running; services that run, start by themselves or are disabled all stay in the list.

## Looked right
Start menu layout, order, delay; taskbar, clock and tray network menus; desktop icon menus; Explorer menus against the CD's; views; Folders pane;
delete, replace, rename boxes (wording equals shell32's dialogs 1011-1015); file, folder, shortcut and drive Properties; first tab of 14 Control Panel
applets; all six Display tabs; Task Manager; Windows Security; Computer Locked and Unlock Computer; Shut Down; Save As, Print, Font; About Windows.
"Looked right" = compared by eye with CD dialogs or from memory; only the places with a reference above were measured.

## Not covered
Second and later tabs of most applets and their sub-dialogs, Add/Remove Programs, Add/Remove Hardware, Scheduled Tasks, Fonts and Printers folders,
Colour dialog, Date/Time from the clock, volume pop-up, copying box, right-drag, Local Users, Disk Management, Log Off box, logon screen, screen savers,
2x, installed system.

# Round 2 (16:08-16:40, final2.iso, own machine)

## Pictures (`rootfs/`, taken from the CD's program files, sizes 16 22 24 32 48 and @2 as the other paneless-* icons)
| Picture | From | Seen in the machine |
|---|---|---|
| shell2/startmenu-customize, -clear (32 and -16, @2) | explorer.exe 107, 108 | customize yes; clear not (this image lacks patch 09) |
| paneless-wab, -mobsync, -osk, -utilman | wab.exe, mobsync.exe 132, osk.exe (16 colours), utilman.exe 102 | yes, Accessories and Accessibility menus |
| applications-administration, preferences-desktop-font, paneless-folder-options | main.cpl 500 and 400, appwiz.cpl 1504 | yes, same as explorer/refs/gbg-controlpanel.png |
| paneless-ncpa-folder (no arrow) | netshell.dll 0 | yes; was only in hicolor, the Start menu needs it in Win2K |
| paneless-history-day, -site, -site-open | shdocvw.dll 20783-20785 | yes |

The icon files must replace those in icons/theme/Win2K and apps/rootfs (same names), or be copied after them. `tools/mk.py` remakes everything.

## Patches
- 10-icons: no arrow on Network and Dial-up Connections (Control Panel, Start menu), Printers folder picture and the line under
  Control Panel in Start > Settings (network/refs/beatty-2000scr1-startmenu.gif), make_resources.sh, build_icons.py, mapping.tsv.
  The generator scripts themselves were not run (their .ico source folder is gone); only their text was changed.
- 11-explorer-history-bar: new `history.py`. Today / days / Last Week / n Weeks Ago, sites, pages; View and Search as on the CD
  (shdoclc.dll 13105-13108, 20847-20856). Sources: Internet Explorer's own history (copied, read only) and the recent files list.
- 12-copy-progress: one large file: bar moves, Cancel and Esc work.
- 13-regional-time-sample: the sample follows the format next to it.

## Findings
| Rank | What | State |
|---|---|---|
| B | Copying one large file: the bar stays empty until the end and Cancel waits for the last byte (seen twice; GIO makes one kernel call). Esc did nothing | patch 12 |
| B | Log Off: 4-6 s nothing at all happens after OK (the sound plays), then about 4 s black. Windows shows "Saving your settings..." (string 1687 on the CD). Seen twice | open, no patch |
| B | Start > Settings: line under Control Panel missing, Printers showed a printer | patch 10 |
| C | Regional Options > Time: sample "09:19:04 PM" beside the format h:mm:ss tt | patch 13 |
| C | Volume pop-up: the first click after logon took more than 1.2 s, later clicks were quick | open |
| C | Administrative Tools has 4 of the usual items (no Component Services, Data Sources, Local Security Policy; from memory) | open |

## Looked right
All tabs of Display, System, Mouse, Sounds, Accessibility, Regional, Date/Time, Users, Folder Options; first four of Power Options;
Add/Remove Programs (3 pages, first page of Windows Components), Add/Remove Hardware up to Finish, Printers, Fonts, Scheduled Tasks,
Network folders, Disk Management, Computer Management, clock double-click, volume pop-up and menu, copying box, replace question,
Shut Down list, 10 of 11 screen savers with Preview.

## Not tested
Starfield, savers' Settings boxes, UPS tab, Add Printer and Scheduled Task wizards, Windows Components beyond page 1, buttons inside
the applets, Disk Management on a real disk, disk full while copying (patch 12), opening a web page from the History bar.
