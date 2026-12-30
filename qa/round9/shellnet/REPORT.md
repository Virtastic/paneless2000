# Round 9, shellnet: files, disks, sharing, permissions, users and networks

`MAP.tsv` has 152 functions: 74 work, 13 partly, 29 not tried, 15 greyed, 9 missing, 7 do not apply, 5 impossible.
Tried with real pointer and key events in a live machine (trial15) and an installed one (final12 with these files), then asked the system
itself (testparm, smbclient, getfacl, lsblk, nmcli, ss). The second computer was a second network client on the same host, not real hardware.
The new windows were looked at in 2x too, except Enter Credentials.

## 1. Repaired or new, most useful first
| What | Before | Now | Proof |
|---|---|---|---|
| **Share a folder** (Properties > Sharing, name, comment, user limit, permissions, hidden `name$`, several names) | greyed | real | second client reads, writes, is refused as set; limit 1 refuses the second user |
| **`\\computer\share`** in the Address bar, list of shares, password question | "path not found" for any server that wants a password | opens | folder opened and read |
| My Network Places: Entire Network, Computers Near Me | jumped back | lists and opens computers that share | WIN2K-PRO opened |
| Map Network Drive: other user, Reconnect at logon | not proven | back after log off and restart | installed machine |
| **Security page**: users and rights of a file or folder | missing | real rights | mary can read, cannot write |
| **Log Off** | programs and network drives of the user stayed | all ended, about 2 s | 0 processes left |
| Internet Connection Sharing | greyed | second network gets address, names and Internet; switching off restores | HTTP through it |
| File and Printer Sharing tick | did nothing | switches the service | port 445 open and closed |
| Shared Folders (shares, sessions, open files, New File Share) | empty | real, can stop shares and close sessions | client was disconnected |
| Change Password | share password would have stayed the old one | both change together | old refused, new accepted |
| Drive label: Properties, Rename, F2; Check Now; Hardware page | not real | real | lsblk |
| Search for Computers | missing | finds announced computers and a typed name | found and opened |
| Search for files | froze with many results, no icons | stays usable, Stop works | 7250 files |
| **Customize This Folder**: background picture, colours of names, folder comment, removal | greyed | real, kept in the folder's own `desktop.ini` as in Windows | file read back; removed without a trace |
| Workgroup change | greyed | real | smb.conf |
| 802.1X | a foreign editor opened | Enter Credentials; the certificate is checked unless the user unticks it | profile right, password in no log |
| Wireless key box | lost the keyboard when the list refreshed | keeps it | simulated radios |
| A drive dragged to the desktop; Sharing... on desktop folders; menu key opens at the item | nothing, missing, at the pointer | as in Windows | seen |

Found in my own work by the last check and repaired: New Share did nothing, the list of share names was drawn far too tall, Tab went to OK
before Comment.

## 2. Needs the owner's decision
1. **Samba in the image** (12.5 MB). Sharing, Shared Folders and the tick need it. It listens to nothing until a folder is shared, takes no guests
   and no SMB 1, and every change asks for an administrator's password. Without the package the Sharing page is not offered at all.
2. **Log Off ends all programs** (`KillUserProcesses=yes`): right for Windows, but `nohup` and `screen` jobs end too.
3. **Locked computer**: the text says only the user or an administrator can unlock it, but any other user can log on beside the locked session.
   Nothing of the locked user is lost or visible. Windows 2000 would refuse, or log the first user off for an administrator.
4. **Recycle Bin size**: the value is stored, nothing enforces it. Windows deletes the oldest files silently; our rule says erasing asks.
5. **Offline Files and My Briefcase**: possible only as a project of its own (copy, conflicts, synchronize). Still greyed.
6. **Quota** (package `quota`, mount options), **encrypting single files** (fscrypt, new keys) and **auditing** (auditd): not started.
7. **Accept incoming connections**: needs a VPN server and opens the computer to the network. Greyed.

## 3. Open, known limits
- 802.1X was not tried against a real server; own certificates (EAP-TLS) still open the foreign editor.
- No real Windows computer was available: neither as a server nor as a client of our shares. Caching settings are stored, unused here.
- Computers that only speak NetBIOS (Windows 2000 itself without additions) do not appear in the lists, and SMB 1 is off for safety: a real
  Windows 2000 computer cannot connect.
- Entire Network stays empty after one of several network cards goes away, until the next logon.
- File rights here know no Deny; Owner can be seen, not changed. Administrative shares (C$) are left out on purpose.
- HTML templates of folders stay greyed: their scripts run when a folder is opened.
- ICS has no port forwarding ("Settings..."). The File and Printer Sharing tick counts for all connections.
- Free icon positions in Explorer, Active Desktop, Work Offline, toolbar Customize: unchanged, missing or greyed.
- Not tried: History, autorun, Open With, Thumbnails, hidden files switch, locked accounts, SFTP, FTP, NFS, phones, BitLocker, btrfs, archives.
- Properties windows of folders have a general icon on the taskbar.

## 4. Where Xubuntu's own abilities are found
Works: Windows shares, WebDAV, LUKS (asks for the password, Eject locks it again), exFAT, NTFS, formatting, labels, access rights, wireless, connection
sharing. No place yet: WireGuard, a hotspot of one's own, the firewall (ufw, off as shipped; whoever turns it on must open port 445 himself).

## For others
- **controlpanel**: `w2kdlg.py` moves with Tab by position; Windows uses the order in the template. At the end of `DlgPage.__init__`:
  `self.set_focus_chain([self.outer[c.id] for c in self.ctrls if c.id in self.outer])` should do it (not tried there; mine sets it for New Share).
- **controlpanel**: Down arrow did not move the choice in the radio buttons of the Sharing page (one try). `w2kdlg.dialog` boxes: Enter in a text
  field does not press OK unless the field gets `set_activates_default`.
- **rootfs / setup**: on the live medium an encrypted USB stick says "password is incorrect" after the right password: casper hides the opened part
  (`UDISKS_IGNORE` on dm-*); `61-paneless-live-usb.rules` lifts this for the stick only. Installed machines are fine.
- **consoles**: `snap_shares.py` is replaced here; Close Open File is missing.
