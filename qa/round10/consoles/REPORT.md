# consoles, round 10

Tried by real pointer and keys in the live machine (final16, 1x) and in an installed machine (1x and 2x, password questions, restarts), and read back
from the system itself.
State of each function: `MAP.tsv`. How to merge: `INTEGRATION.md`. Pictures: `screenshots/`.

## Built
- **MMC** (`mmc`, `paneless-mmc`): own consoles with several windows, Add/Remove Snap-in with extensions, folders, Favorites, taskpads and their two
  wizards, Customize View, options, user modes, .msc files with a type and an icon. Layouts from the CD's mmc.exe and mmcndmgr.dll.
- **Group Policy** (`gpedit.msc`): 18 policies of the CD's SYSTEM.ADM with its own words, and Security Settings. Each one is obeyed by a program here.
- **System Information**: .nfo files, Find, Print, Basic/Advanced.
- **Device Manager**: Print, USB hub pages, Power Management. **Disk Management**: Change Drive Letter, Rescan, View > Top/Bottom/Settings.
- **Backup**: the 5 types, exclude list, restore choices, reports, System State. It is restored to another folder only.
- **Scheduled Tasks**: several schedules, repeat, end date, idle, time limit, power, log, Pause/Continue, Stop Using, rename.
- **Local Users**: rename, Profile page. **System**: Startup and Recovery (list time, automatic restart), delete a user's profile.
- **Task Manager** keeps its frame when it comes back from the tray. Names: `cmd.exe` for shell command lines, not the command text.
- Keys: letters jump in lists and trees, Left/Right in trees, menu key and Shift+F10, F2, Enter and Tab in template dialogs.

## Left out, and why
- WMI Control, Component Services, Data Sources (ODBC), Removable Storage console, Telnet Server, fax console: nothing real behind them.
- Policies that would weaken security (no lock, no password change, no updates) or steer parts that do not exist here.
- Roaming profiles, logon scripts, Connect: need a server. Memory dump, default system in Startup and Recovery: grey.

## Built, but not tried
- Password questions of secpol and of Pause in Services on an installed machine; "stop the task at this time"; Save As Text from the msinfo32 window.
- Backup: printing a report, Schedule together with a type, mounted drives. Disk Management: properties of Logical Drives, SMART.
- Policies NoFavoritesMenu, Intellimenus, StartMenuLogOff (the other 15 were seen acting). Battery choices of tasks: no battery in the machine.
- After the last two edits (order of an `import`, one line of `w2kui.py` left to look's patch) only the syntax and the patches were checked again.

## For others
- `paneless-cpl`: several lists (Sounds events and others, about lines 820, 1125, 1200, 1976) look for typed letters in the picture column.
- `sudo` in cmd shows "[sudo: authenticate] Password:".
- Setup makes the first user a member of `lxd` (stock Ubuntu). That equals full control of the computer without a password: the owner may want to know.
- cpl2 `w2kdlg.py`: a click on the text of a drop-down list in a template dialog does not open the list (only the arrow does); Tab goes by position,
  not in the template's order. `tpl.py` of the consoles sets the order itself (`set_focus_chain`); the same line would help every template dialog.
- `admintools` consoles do not end on SIGTERM.
- systools' `w2kui.py` was an older copy of admintools'; patch 03 makes them equal.
