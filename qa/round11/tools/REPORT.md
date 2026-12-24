# Round 11, area tools

Everything was tried with real mouse and keyboard events in a live machine and an installed machine made from final18 (release 6), and the system itself was asked.

## The look (raw px different, release 6 -> now; in brackets without the picture's own colour scheme)
Services 60661 -> 15989 (2475), service Properties 27456 -> 14139 (5178), System Information 51200 -> 15929 (2182), Device Manager 18523 -> 8611 (982),
Registry Editor 26454 -> 16120 (3860), Network and Dial-up Connections 21580 -> 17507 (7153), Folder Options View 7246 -> 5112,
Backup Wizard "Items to Back Up" 110918 -> 11104 (2694). What is left is contents (names, values, ticks) and the Windows Classic scheme of the Resource Kit pictures.
No window is pixel-equal. Disk Management: other disks in the picture, compared at 4x only. Performance and Event Viewer: only a pre-release and a Japanese
picture exist, looked at side by side. Paint: its 16 tool pictures are drawn pixel for pixel as in the CD's bitmap 859; the rest of the window has no English picture.
All these windows and the new ones were looked at again at 2x: exactly doubled, crisp. `screenshots/` has one picture of each.
On the Certificate Store page the sentence ends at "a location for": the CD's template gives it one line only, so it is cut there as well.

## Added
- Certificates: personal store, Import and Export Wizard, delete. Only the user's own; authorities in a file are never stored; exported keys always need a password.
- DirectX Diagnostic Tool: Test DirectDraw, Test Direct3D (software; hardware needs a real graphics chip), Test Music.
- Computer Management > Logical Drives > Properties: the real drive Properties.
- Backup and Restore Wizards laid out as the original's.
- Add/Remove Programs > Set Program Access and Defaults (per user).
- Servers in Explorer: `ftp://` typed into Run opens a folder (it went to the browser, which cannot do it), New Folder works on servers, windows refresh, the right question before deleting.
- Menus of the consoles: one event, volume or folder in a list has its own commands only; the marked line stays navy while a menu is open, a right click takes the
  keyboard to the list. No picture of these menus was found: they follow what mmc is known to do.
- Phones: stay in My Computer after opening, camera icon instead of a drive letter.

## Found and fixed: urgent
**Release 6 lost the Sharing and Security pages of every folder, and the Properties of drives do not open.** `SharingPage.remove()` hides `Gtk.Fixed.remove`, which `w2kdlg.py` calls since round 10. Patch 10.

Also: with the narrower tree Performance showed one of its 15 buttons only (GTK drops moves made while it lays out). Patch 16.

## Proven without a change
- `recover` on a damaged stick image (99904 of 104000 bytes, zeros in the hole); SMART: a virtual disk with a warning gives "Windows - Hard Disk Failure" within
  10 minutes and at the next logon; critical battery (the kernel's pretend battery): box at 9 %, standby at 3 %.
- msinfo32 Find and Print, Device Manager Print (a print receiver got the pages), Last Known Good Configuration, "Allow system to be shut down without
  having to log on" (password asked), standby locks the computer, Search > Internet, Start menu Add/Remove, btrfs stick, phone over MTP, dxdiag's report file.

## Not proven
- sftp and NFS places (no server without root or new packages), Test DirectSound after the change, the hardware cube of Test Direct3D (needs a real graphics chip), PTP cameras,
  BitLocker disks, Bluetooth, screen brightness, audio CD.
- "Enable VGA Mode" shows garbage in this virtual machine (its graphics card stays at 640x480 while the system draws 1280x800). Try it once on the Pixelbook.
- DirectPlay test and account lockout do not exist.

## For others
- `aclui.py` `AclPage` has its own `remove()` as well: the same trap. In `w2kdlg.py` `Gtk.Fixed.remove(self, outer)` would be safer (file of the dialogs agent).
- GTK lists elsewhere: the scroll bar begins below the header, in the original beside it.
- Explorer and other GTK lists probably lose the navy line while a menu is open, too (GTK counts an open menu as lost focus): `w2klist.focused()` shows the way round it.
- The theme's `notebook > stack` border picture is not drawn at some sizes (seen at 392 px).

## For the owner to decide
- Start menu entry "Set Program Access and Defaults" at the top, as Service Pack 4 has it: the Start menu would no longer equal the reference picture.
- Account lockout after wrong passwords: possible with `pam_faillock`, which is already in the system, but it changes how every logon works and can lock the owner out.
- A real SMART self-test or NFS places would need new packages (smartmontools, nfs-common); neither is needed for what works now.
