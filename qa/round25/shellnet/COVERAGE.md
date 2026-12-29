# Coverage: shellnet, shell, look (release 22 = Service Pack 6, machine r25shellnet, 2026-12-29)

## Compared
- About 50 DLL and EXE files of the CD (shell32, browselc, shdoclc, netshell, netcfgx, rasdlg, printui, localui, tcpmonui, aclui, objsel,
  dsquery, dskquoui, docprop/2, cscui, syncui, mobsync, mprui, netplwiz, netid, ieshwiz, explorer and others): over 400 dialogs and the
  menus, their texts looked up in our source by a script. A text that is not found does not prove that a function is missing under
  another wording; the rows of FINDINGS.tsv say which kind of evidence they have.
- 74 rows in FINDINGS.tsv: 4 hollow, 34 greyed, 18 missing, 10 partial, 5 untested, 3 impossible; 27 of them are not in the map.

## "Works" rows with the real effect checked in the machine
| Tested through the window | Real system | Result |
|---|---|---|
| Read-only | mode 644 to 444 | true |
| Hidden | name in the folder's .hidden, file gone from view | true |
| Security page: Everyone, Read off | getfacl other::--- | true |
| Share this folder (password asked) | smb.conf, smbd active on 445 | true |
| File and Printer Sharing tick | second card: port 445 closed when off, open when on again, no restart needed | true |
| \\computer: list of shares, password | smbd session | true |
| Map Network Drive Z:, write a file | smbstatus, file on the server; reconnect flag stored, new logon not tried | true |
| Search for contained text | finds the file | true |
| Delete to the Recycle Bin, Ctrl+Z | Trash/files and back | true |
| LAN Disable, Enable | nmcli disconnected, connected | true |
| Rename the connection | stored and shown | true |
| Interface metric 55 | ip route metric 55 | true |
| Show icon in taskbar | icon gone | true |
| Taskbar: Auto hide, Show clock, small icons | seen on the panel | true |
| Display Favorites, Display Logoff | seen in the Start menu | true |
| Display Administrative Tools, Expand Control Panel, Personalized Menus | stored only seen, menu not opened | not proven |
| Printer priority | new job has priority 30 | true |
| Server Properties: Log boxes | LogLevel warn to info in cupsd.conf | true |
| Properties of a file: Summary | no such page | FALSE |
| Search slow files | tick never read (code) | FALSE |
| Delete on a share | hangs, nothing happens | FALSE |

Set at CUPS level only, not through the window: separator page, pause, cancel, refuse. Seen but not changed: Folder Options, Drive C:
pages, Recycle Bin Properties, My Documents Properties, TCP/IP DNS page. In all 22 controls proven, 3 false (one of them by code only).

## Not reached
Right-button drag, Send To, Briefcase, Synchronize and Offline Files, Customize This Folder, File Types, quota, EFS, auditing, ownership,
Bluetooth, Wi-Fi, 802.1X, VPN and PPPoE calls, connection sharing, incoming calls, domain accounts, profiles, a real test page, hardware rows.
