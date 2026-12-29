# Coverage: shellnet, shell, look (release 22 = Service Pack 6, machine r25shellnet, two passes, 2026-12-29)

- Compared: about 50 DLL and EXE files of the CD, over 400 dialogs and the menus, texts looked up in our source by a script. A text not
  found does not prove a missing function; each row of FINDINGS.tsv says its kind of evidence.
- 80 rows: 5 hollow, 36 greyed, 18 missing, 13 partial, 5 untested, 3 impossible; 33 not in the map.

## Operated through the window, real effect checked in the machine
| Tested | Real system | Result |
|---|---|---|
| Read-only, Hidden, Security (Everyone Read off) | mode 444, .hidden, getfacl | true |
| Share a folder, sharing tick per card, \\computer, Map Drive Z: | smb.conf, port 445, smbstatus | true |
| Search text, Recycle Bin and Ctrl+Z | file found, Trash and back | true |
| LAN disable, enable, rename, metric 55, tray icon | nmcli, ip route | true |
| Printer priority, server log boxes, test page | job 30, cupsd.conf, 223,998 bytes at a port | true |
| Taskbar: Always on top, Auto hide, clock, small icons | panel; Notepad maximized covers the bar | true |
| Start menu: Favorites, Logoff, Admin Tools, Expand Control Panel | seen in the open menu | true |
| Start menu: Clear, Advanced | recent list emptied, folder opens | true |
| Right-button drag: Move, Copy, Create Shortcut | files on the desktop | true |
| Send To: Desktop, My Documents | files there | true |
| Folder Options > General: single click, own window | opens so | true |
| Folder Options > View: full path (2), hidden files, extensions, My Documents icon | at once | true |
| File Types: New, Edit action, Delete | mime store, context menu | true |
| Customize This Folder: picture, comment | desktop.ini, Folder Settings | true |
| Owner, Encrypt, Auditing, Quota with deny | root owner, ext4 flag E, event, user stopped | true |
| Briefcase: add, Update All | content copied | true |
| Offline Files: wizard, server stopped, Synchronize | file still listed, balloon, new file fetched | true |
| Wi-Fi (mac80211_hwsim): list, wrong key, right key | error text, address by DHCP | true |
| Connection sharing to Wi-Fi | separate client: ping and DNS through NAT | true |
| Bluetooth (btvirt): find, passkey, pair | bluez Paired, Bonded, Trusted | true |
| Incoming Connections | charon 500/4500, xl2tpd 1701 listen | starts; no call made |
| VPN PPTP to an address without server; join an unknown domain | errors 678; "does not exist" | texts right |
| Summary page; Search slow files; Delete on a share; Encrypt another owner's file | - | FALSE |

## Not reached, or opened only
Opened only: Start menu Add and Remove, Quota Entries, Offline Delete
Files and Advanced, Network ID wizard. Stored only: Personalized Menus, remember views, Scroll the Programs menu, Expand My Documents,
Network and Printers (arrows seen for the last two, not opened). Not tested: Re-sort, File Types > Change, Remove
customizations, 802.1X, PPPoE, a completed VPN call either way, a real domain, profiles, Bluetooth sound and files, real radios.
