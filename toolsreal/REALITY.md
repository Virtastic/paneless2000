# What is real behind the Windows 2000 tools

How to read this:
- **real** = the control changes or reads the real system. **shows only** = real data, nothing to change. **greyed** = Linux has no such thing, so
  the control is grey or says so. **FAKE** = invented data, or a control that did nothing.
- "Proven" = used by hand with mouse and keyboard in the trial2 live system (VM, 1x), then the system itself was asked with the command named here.
- "not tested" means exactly that.
- At 2x (2400x1600) these were only looked at: Performance with Add Counters, Services, Disk Management, Task Manager, Local Users and Groups with
  New User, Disk Defragmenter, Folder Options, Registry Editor. All sharp, nothing cut off.
- The live session never asks for a password, so the password prompt itself was not seen.

## Performance (Administrative Tools)
| Item | Control | In Xubuntu | How proven | Before | Now |
|---|---|---|---|---|---|
| System Monitor | Chart, histogram, report | /proc, /sys | processor line against an own /proc/stat reading (50 %) | FAKE: the menu entry opened Task Manager | real |
| System Monitor | Add Counters, Explain, 6 property pages | /proc, /sys | counters appear and move | missing | real |
| Counter Logs | New, Start, Stop | systemd user unit, CSV in ~/PerfLogs | `systemctl --user`, file on disk | missing | real |
| Alerts | New, Start | systemd user unit, journal, message box, starts a counter log | `journalctl`, box on screen | missing | real |
| Trace Logs | page | none | the page says why there are none | missing | message |
| Console | New, Open, Save; view a log in the chart; copy and paste | files | not tested | missing | not tested |

## Local Users and Groups
| Item | Control | In Xubuntu | How proven | Before | Now |
|---|---|---|---|---|---|
| Users | New User, Delete, Set Password | useradd, userdel, chpasswd (password asked by polkit) | `getent passwd`, `su`, `passwd -S` | greyed | real |
| Users | Properties: groups, disabled, cannot change password | gpasswd, usermod, chage | `getent group`, `passwd -S`, `chage -l` | shows only | real |
| Groups | New Group, members, Delete | groupadd, gpasswd, groupdel | `getent group` (gone after Delete; Enter keeps it) | greyed | real |
| Groups | Description | none | - | greyed | greyed |
| Safety | system accounts, last administrator, odd names | helper refuses | 12 forbidden requests, 12 refused | - | real |

## Disk Management
Tested on a 512 MB virtual USB stick only. What is refused, and how that was checked:
- live CD, CD drive, swap, a disk of another size than shown: refused in the VM.
- the disk of an installed system: the check function alone was run, read-only, on a real PC (btrfs on NVMe). It refused every partition of that disk.
  Not tried through the window on an installed system.
- write-protected disk, system on several btrfs disks, ZFS (everything is refused then): in the code, not tested. The last two were added after the VM
  tests, so Format and Delete were not run again with them.

| Item | Control | In Xubuntu | How proven | Before | Now |
|---|---|---|---|---|---|
| Disk list | sizes, file systems, letters | lsblk, UDisks | `lsblk` | shows only; letters differed from My Computer | real, same letters |
| Partition | Create, Delete (warning, safe button is default) | UDisks | `lsblk`, `blkid` | greyed | real |
| Partition | Mark Active | UDisks | boot flag 0x80 | greyed | real |
| Volume | Format (FAT32, NTFS, ext4) | UDisks, mkfs | FAT32 and NTFS by `blkid`; ext4 not tested | greyed | real |
| Volume | Label, Check Now | UDisks | `blkid`; NTFS check ran. System disk check not tested | greyed | real |
| Volume | Change Drive Letter | none | - | greyed | greyed |

## Services
| Item | Control | In Xubuntu | How proven | Before | Now |
|---|---|---|---|---|---|
| Stop | also asks about dependent services | systemd | CUPS: 4 units inactive, `lpstat` says not running | looked stopped, came back through its socket | real |
| Start, Restart | | systemd | CUPS active again; cron has a new process number | real | real |
| Startup type | Automatic, Manual, Disabled | enable, disable, mask | `systemctl is-enabled` | real | real |
| Critical services | Stop, Restart | logon screen, message bus and so on | greyed for lightdm | could be stopped | greyed |
| Pause, Resume | | | not tested | - | not tested |
| Log On, Recovery, start parameters | | unit file | - | looked editable (parameters) | shows only, greyed |

## Event Viewer
| Item | Control | In Xubuntu | How proven | Before | Now |
|---|---|---|---|---|---|
| Logs | list, details | systemd journal | own test entry with `logger` appears | real | real |
| Clear all Events | save first? Yes, No, Cancel | journalctl --rotate, --vacuum | No: 5 lines left. Yes, then Save cancelled: all 3818 lines kept | cleared even when the save was cancelled | real |
| Open Log File, New Log View | | none | - | greyed | greyed |
| Filter, Find | | | not tested | - | not tested |

## Device Manager
| Item | Control | In Xubuntu | How proven | Before | Now |
|---|---|---|---|---|---|
| Tree | devices | sysfs, udev | matches the VM's hardware | real | real |
| Disable, Enable | | driver unbind and bind | sound card gone from /proc/asound, then back | real | real |
| Safety | disk controller in use; Pixelbook speaker amplifier | helper refuses | disk controller refused; amplifier rule not tested (no such hardware in the VM) | amplifier could be disabled | real |
| Update Driver | | our Windows Update window | window opened | dead | real |
| Uninstall | | none | - | greyed | greyed |

## Task Manager
| Item | Control | In Xubuntu | How proven | Before | Now |
|---|---|---|---|---|---|
| Applications | End Task | closes the window | Calculator's process gone | real | real |
| Applications | End Task on a hung program | End Program box | one box, in front; End Now ended the process | two boxes | real |
| Applications | Large Icons, Small Icons, Details | view | seen | FAKE: menu did nothing | real |
| Processes | list, CPU | /proc | `ps`; a busy process shows 25 % of 4 processors | real | real |
| Processes | End Process | kill | process gone; Enter = No keeps it | real | real |
| Processes | Set Priority | renice, higher ones through the password prompt | nice 19, -10, 0 in `ps` | higher always "Access is denied" | real |
| Performance | numbers, graphs | /proc | `free`, `nproc` | real | real |
| Windows menu | Tile Horizontally | window manager | windows moved | real | real |
| Applications | Switch To | window manager | Calculator became the active window | real | real |
| Applications | New Task | same names as Start > Run (`programs.txt`) | `calc` and `control mouse` started | "Windows cannot find 'calc'" | real |
| Select Columns, Update Speed, Go To Process, Cascade | | | not tested | - | not tested |

## Computer Management
| Item | Control | In Xubuntu | How proven | Before | Now |
|---|---|---|---|---|---|
| Pages | tree | - | 36 pages opened one by one: data, or a text that says why there is none. Conflicts, Forced Hardware and Infrared are empty lists in the VM | - | real |
| Indexing Service | page | none | not opened (another session changes its text) | - | not tested |
| All consoles | arrow keys in the tree | - | whole tree walked by keyboard | no focus, Right and Left did nothing | real |
| System Information | I/O, Memory | sysfs | plausible ranges per device | **wrong: every line said 0x0000-0x0000** | shows only |
| System Information | summary, IRQ, DMA, components | /proc, /sys, udev | looked at | shows only | shows only |
| System Information | Software Environment pages | | not opened | - | not tested |
| Shared Folders | Shares, Sessions, Open Files | Samba, not installed | says File and Printer Sharing is not installed | - | message |
| Shared Folders | with Samba installed | | not tested | - | not tested |
| Removable Storage | | none | says what it is for | - | message |
| Logical Drives | list | lsblk | matches; C: is missing in the live session only | shows only | shows only |

## Registry Editor
| Item | Control | In Xubuntu | How proven | Before | Now |
|---|---|---|---|---|---|
| Edit value | DWORD in HKEY_CURRENT_USER | GSettings | `gsettings get`: false, after No still false, after Yes true | real, but Enter did nothing | real |
| Find | Find Next | - | found the value | real, but Enter did nothing | real |
| HKEY_LOCAL_MACHINE, HKEY_CLASSES_ROOT | | real system data | read-only in the code, not tried | shows only | shows only |
| Import, Export, Xfce settings | | | not tested | - | not tested |

## System Tools
| Item | Control | In Xubuntu | How proven | Before | Now |
|---|---|---|---|---|---|
| Backup | Backup page | tar.zst archive | 7 files listed by `tar`, contents read back | real | real |
| Backup | Restore page | unpacks to the original place | deleted file is back with the same SHA-256; a changed file was not overwritten, as the box says | real | real |
| Backup | opens on the page that was asked for | - | Backup page seen after `paneless-ntbackup --tab backup` | always Welcome | real |
| Backup | Emergency Repair Disk, 2 of 3 replace options | none | - | greyed | greyed |
| Backup | Schedule Jobs, wizards | systemd user timer | not tested | - | not tested |
| Disk Cleanup | Recycle Bin | trash folder | 30 MB: free space grew by 40 MB in `df`, trash empty | 0 KB in the live session | real |
| Disk Defragmenter | Analyze | dumpe2fs, e4defrag | ext4 test volume with 4 files of 60 pieces | real for ext4, **FAKE for others: the coloured bar was invented** | real, or says it cannot analyze |
| Disk Defragmenter | Defragment | e4defrag, TRIM on SSD | `filefrag`: 60 pieces each, then 1 each | real, but USB volumes were missing | real |
| Disk Defragmenter | Red share of the bar | - | the amount is real, the place on the disk is not known; the report says so | not said | said |

## Windows Security (Ctrl+Alt+Del)
| Item | Control | In Xubuntu | How proven | Before | Now |
|---|---|---|---|---|---|
| Change Password | OK | passwd (PAM) | wrong old password refused; after the change `su` takes the new one only; no password in the journal | real | real |
| Lock Computer | | LightDM lock | screen switched to the logon screen; wrong password refused, right one returns to the session | real | real |
| Task Manager, Log Off, Shut Down, Cancel | | | not tested from this box | - | not tested |

## Tray
| Item | Control | In Xubuntu | How proven | Before | Now |
|---|---|---|---|---|---|
| Volume | slider, Mute | PipeWire | `pactl`: 40 to 50 %, muted, not muted | real | real |
| Network | right-click: Disable, Enable | NetworkManager | `nmcli`: disconnected, connected | real | real |
| Network, Volume | tooltips, menus | - | seen; the other menu commands not used | real | real |
| Update icon | tooltip | - | right-click shows nothing; click not tested | - | open |
| Taskbar menu | shown | - | seen; belongs to taskbar2/ | - | - |

## Desktop
| Item | Control | How proven | Before | Now |
|---|---|---|---|---|
| My Documents | Explore, Search, Properties | right window opens | real | real |
| My Computer | Open, Search, Manage, Map and Disconnect Network Drive, Properties | right window opens; no network drive was connected | real | real |
| My Network Places | Open, Properties | right window opens | real | real |
| My Network Places | Find Computer | opens My Network Places, not the computer search | not right | **open** |
| Recycle Bin | Open, Properties | right window opens | real | real |
| Internet Explorer | Properties | right window opens | real | real |
| Empty desktop | New > Folder | folder is on the disk, name ready to edit | real | real |
| Empty desktop | Properties | Display Properties opens | real | real |
| Text file | double-click | opens in Notepad | real | real |
| Quick Launch | Show Desktop | window manager state 1, then 0 | real | real |
| Quick Launch | Internet Explorer, Outlook Express | both open (seen at 2x) | real | real |
| Create Shortcut, Delete, Rename, Send To, Arrange Icons | | not tested | - | not tested |

## Folder Options and Open With
| Item | Control | In Xubuntu | How proven | Before | Now |
|---|---|---|---|---|---|
| View | Show hidden files | Explorer | hidden file appears in My Documents | real | real |
| View | compressed colour, protected files, separate process | none | - | **FAKE: saved, nothing read it** | greyed |
| General | Web content on my desktop | none | - | **FAKE: saved, nothing read it** | greyed |
| Offline Files | | none | - | greyed | greyed |
| Other settings | | read by Explorer (in the code) | not tried | - | not tested |
| Open With | Always use this program | `xdg-mime` | default for text files changed to Notepad | real | real |

## Start menu
Every entry below was started from the trial2 menu and its window looked at. That proves the right program starts, not that every button in it works.

Windows Update, Magnifier, On-Screen Keyboard, Utility Manager, Network and Dial-up Connections, Sound Recorder, Volume Control, Windows Media Player,
FreeCell, Minesweeper, Solitaire, Backup, Character Map, Disk Cleanup, Disk Defragmenter, Getting Started, Scheduled Tasks, System Information,
Calculator, Command Prompt, Imaging, Notepad, Paint, Windows Explorer, WordPad, Document Viewer, Internet Explorer, Excel, PowerPoint, Word,
My Documents, Control Panel, Printers, Taskbar & Start Menu, Search For Files, Search On the Internet: right window.

| Entry | What happened |
|---|---|
| Narrator | no window (being made in appsnew/) |
| HyperTerminal | opens a modern terminal (being replaced in appsnew/) |
| Synchronize | opens Gigolo, a modern window: **still breaks the look** |
| Outlook Express | first start took more than 45 seconds in the VM; from Quick Launch it opened within 20 seconds |
| Run, Shut Down | not tested in this run |

## Still open
| What | Where |
|---|---|
| Synchronize opens a modern window and leaves a modern tray icon | `appsnew/refs/mobsync` is an empty folder, so somebody may have it planned |
| Find Computer opens My Network Places | deskmenu/ |
| Update icon in the tray has no right-click menu | winupdate/ or tray/ |
| My Computer shows other drive letters than Disk Management **in the live session only**: the live installer hides all disks from the desktop (`/run/udev/rules.d/10-udisks-inhibit.rules`), so Explorer counts letters itself. Not checked on an installed system | explorer/ |
| Drive letters after a real start with patch 12: only tested by asking udev again in the running VM | next build |
| The Open box ignores the start folder that Performance asks for | filedlg/ |
| Typing in a console list shows a small modern search box | admin tools |
| Computer Management gets wider when the Defragmenter page is opened | admin tools |
| No real screenshot of Local Users and Groups found in the tree, so that window was not compared | - |
