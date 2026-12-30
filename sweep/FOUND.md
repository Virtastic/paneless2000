# Sweep: screens that did not look like Windows 2000

2026-12-22, trial3 image plus the current tree, one VM at 1x. Pictures: `sheets/` (everything walked), `compare-*.png` (real next to ours; the
"real" half is the dialog template from the Windows 2000 CD drawn to scale, except Shortcut, which is a photo of the real window).
Looks right and is not listed: see the sheets. They were taken along the way, so some pictures show the state before a fix (for example `z-lnk`, the
program menu with HexChat). Known items of other folders are left out.

## Fixed (worst first)
| Surface | How reached | What was wrong | Fix | Picture |
|---|---|---|---|---|
| Map Network Drive | Explorer > Tools; My Computer / My Network Places menu | opened a modern Xfce program (gigolo) or nothing | patches 01, 02, 04 + rootfs: real drive letters, mounted by GVfs, come back at logon | compare-map-network-drive |
| Disconnect Network Drive, Connect As, Enter Network Password | same menus; a protected folder | missing | 01, 02 + rootfs | compare-disconnect-network-drive, -connect-as, -enter-network-password |
| My Network Places | desktop | no Add Network Place, Entire Network or saved places | 01 + rootfs (wizard) | compare-add-network-place |
| Format | right-click a drive | missing or modern | 01, 02 + rootfs; uses toolsreal's guarded `diskops.py` | compare-format |
| Add to Favorites, Organize Favorites | Explorer > Favorites | missing windows | 02, 03 + rootfs | compare-add-favorite; Organize: sheets fixed-shortcut-... |
| Synchronize | Explorer > Tools, Start > Accessories | missing | 02, 05 + rootfs | compare-synchronize |
| Properties > Shortcut | right-click a shortcut > Properties | no Shortcut tab; then the program's internal name in Target | 01: Windows name and folder from `programs.txt`, translated back when changed; wrong name gives Windows' own message | compare-shortcut-properties |
| Properties > General > Location | a tool in Administrative Tools | internal folder name | 01: All Users\Start Menu\Programs\Administrative Tools | sheets fixed-shortcut-... |
| Recycle Bin Properties | from an Explorer window | plain message box | 01: the real sheet; its "do not move" and "confirm" settings now count in Explorer too | sheets files-and-questions |
| Error Deleting / Copying | delete a protected file | the progress box covered the error box | 01 | sheets files-and-questions |
| Every template box | all cpl2 windows | 10 px too tall | 02 (w2kdlg.py) | compare-*.png |
| Program icons in folders | Explorer | the theme's generic picture won from the program's own | 01 | sheets explorer |
| Search, Folder Options | Start > Search; Tools | underscores in labels, menu entries without effect | 03 | sheets programs |
| .csv file | double-click | LibreOffice "Text Import" box | 06: opens straight in Excel | sheets programs |
| Extra Start menu entries, C.UTF-8 language | live session | "Firefox" and "Thunderbird Mail" next to the Windows names | 07: `locale=en_US.UTF-8` on the live kernel line | sheets start-menu-and-keys |

## Not fixed
| Surface | How reached | Why |
|---|---|---|
| Network connection editor (nm-connection-editor) | Internet Options > Connections, VPN and PPPoE | needs a new wizard and property sheets; belongs to network/ + inetcpl/ |
| Xfce Display window | the screen key (XF86Display) | one line in keys/ `keyboard-shortcuts.xml`: call `paneless-cpl2 display` |
| system-config-printer | Print > Find Printer; only as fallback elsewhere | shellfolders/ and filedlg/ own it |
| Media Player's own Parole windows | open with Parole | appsreal/11 makes our Media Player the default |
| Firefox Certificate Manager | Internet Options > Content > Certificates | security box: content left as it is |
| Shortcut key, Run, Change Icon, "Run as different user" | Shortcut tab | nothing real behind them yet: grey |
| Find Target | Shortcut tab of our own programs | grey: the folder would show internal file names |
| Program files in `C:\usr\local\bin` | typed address | real file names carry the internal name; hiding them was not asked |
| Recycle Bin maximum size | Recycle Bin Properties | stored, not enforced |
| Entire Network | My Network Places | empty when no computer answers |
| .exe right-click | Explorer | shows "Open With", has no "Run as..." |
| Imaging | open a picture | one toolbar row instead of two |
| Print icon, Help right pane | Print; Help | icon small; pane sometimes scrolled or grey at start |
| Empty Office frame | close the last document | title "LibreOffice 26.2" |
| "Searching for Scanners..." | Scanners | simple-scan's own text |
| Volume label of the CD | My Computer | build.sh, owner decides |
| First .exe in the live session | double-click | writes about 1.1 GB of Wine files into memory |
