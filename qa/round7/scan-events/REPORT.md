# Round 7, scan-events: windows that appear by themselves

Image: final3.iso, live session in a VM (1280 x 800). Severity: A = Linux name or foreign window in normal use, B = visibly
not Windows 2000, C = small or rare. "OK" = nothing to repair. Summary at the end.

| Event | How triggered | What appeared | Like Windows 2000? | Sev. | Patch |
|---|---|---|---|---|---|
| Any key combination bound in xfconf and marco | each pressed | the Windows 2000 function, or nothing; no Linux function left | yes | OK | - |
| Print Screen, Alt+Print Screen, Shift+Print Screen | pressed | nothing visible (picture on the clipboard) | yes | OK | - |
| Volume keys, mute | pressed | tray icon changes, no on-screen display | yes | OK | - |
| Brightness, keyboard light, touchpad, WLAN keys | pressed | nothing (the VM has no backlight) | on real hardware not triggered | - | - |
| First key press after logon | pressed | once a balloon "Sticky keys are enabled" although they were off; not reproduced | no | B | 03 |
| Shift five times, right Shift 9 s | pressed | nothing | Windows 2000 offers StickyKeys | C | open |
| On battery, charging, full | fake UPower | only the tray icon | yes | OK | - |
| Battery low / critical | fake UPower | boxes Low Battery / Critical Battery; closed by the charger | yes | OK | - |
| Lid closed and opened | fake UPower | dark, then Computer Locked / Unlock Computer | yes | OK | - |
| Administrator password box (polkit) | pkexec, systemctl, pkcheck | right window, but the text says "super user", "cups.service", "Ubuntu Pro" | text no | A | 01 |
| All 269 polkit actions that ask for a password | every message run through the new table | 8 stay as they are (our own texts), none names Ubuntu, root, daemon, snap | yes with 01 | A | 01 |
| Stick plugged in, taken out | QEMU USB disk | tray icon Unplug or Eject Hardware | yes | OK | - |
| Stick pulled while its window is open | QEMU | "Unsafe Removal of Device" is right; then F5: "C:\run\media\...\KINGSTON is not accessible" | no | A | 02 |
| Unformatted stick opened | QEMU | "does not contain a recognized file system" | Windows 2000 offers to format | B | 02 |
| Encrypted stick plugged in | QEMU, LUKS | called "67 MB Encrypted (D:)" and moves the CD drives to E: and F: | no | B | 02 |
| Encrypted stick opened | same | GTK's window "Authentication Required" without a title, "Connect" | no | A | 04 |
| Password for a network folder; question about an unknown server | the same requests as gvfsd-smb and gvfsd-sftp send | the same GTK window | no | A | 04 |
| Phone, camera, USB sound, second keyboard, in and out | QEMU usb-mtp, usb-audio, usb-kbd | nothing | acceptable (Windows 2000: Found New Hardware) | C | open |
| Network cable out and in | QEMU link | tray icon with the red X | yes | OK | - |
| Network connection switched off and on | nmcli | tray icon goes and comes | yes | OK | - |
| Keyring: create, unlock, wrong password | own keyring | "Protected Storage" boxes | yes | OK | - |
| GPG password | gpg -c | title "[33008]@WIN2K-PRO (gpg -c ...)", "Passphrase:" | no | B | 03 |
| sudo in the command window | typed | "[sudo: authenticate] Password:" | only for people who type sudo | C | open |
| Encrypted stick: wrong password, then the right one | QEMU, LUKS | "F:\ is not accessible. The password is incorrect or the device is not ready."; then it opens | yes with 02, 04 (live session: opening is refused by a live-only rule; tested with that rule removed) | - | 02, 04 |
| Encrypted stick pulled out while open | QEMU | no "Unsafe Removal" box | no | C | open |
| Stick ejected while a program uses it | Explorer > Eject | GTK window; now "Problem Ejecting Device", Cancel / Eject Anyway | yes with 04 | A | 04 |
| NTFS and ext4 stick in and out | QEMU | NTFSDISK (F:), data (G:), drives come and go | yes | OK | - |
| Second monitor plugged in | `xfce4-display-settings -m`, as xfsettingsd calls it, with a fake xrandr | Xfce's own window; now a Display Properties question, then "Monitor Settings" that goes back after 15 s | yes with the wrapper | A | rootfs |
| Accessibility key notices | the real texts sent | "Sticky keys are enabled" / "disabled" | reworded; the untrue one dropped | B | 03 |
| Program update, firmware, new release, printer added | the real texts sent (notify-send) | "Automatic Updates" and printer balloons, no Ubuntu name | yes | OK | - |
| Updates waiting; restart needed | paneless-update-notifier --demo-updates, --demo-restart | balloons "New updates are ready to install", "Updating your computer is almost complete" | yes | OK | - |
| Bluetooth notices, VPN failed | the real texts sent | "bnep0", "/dev/rfcomm0", "no valid VPN secrets" | no | C | 03 |
| Unknown sender says "killed by the OOM killer", "a hard disk is likely to fail" | sent | balloon with the sender's words | text stays (must be known) | C | open |
| Folder names after a language change | xdg-user-dirs-gtk-update with another language | nothing | yes | OK | - |
| Damaged .bmp .wav .mid .wmv | opened | Paint and Windows Media Player error boxes | yes | OK | - |
| Damaged .flatpakref | opened | Setup wizard with a Python error text | no | B | 05 |
| .swf and other rare film and text types | opened | "Parole Media Player" | no | A | 06, and scan-programs 03 |
| .cer, .p12 | opened | GNOME certificate viewer, "Could not display" | no | B | open |
| Damaged Office files | opened | Word with rubbish; for a moment the title "bad.ppt - Microsoft Office Word" | roughly | C | open |
| .xyz, .torrent (no program) | opened | nothing from outside; Explorer shows Open With | yes | OK | - |
| Locked folder, no-write folder, read-only file, name taken, bad name, name too long, file exists | Explorer, keyboard and mouse | the Windows 2000 boxes | yes | OK | - |
| Disk nearly full | 47 MB left | "Disk Low / Disk Full" with Disk Cleanup | yes | OK | - |
| **File dragged onto the Recycle Bin on the desktop** | mouse | the bin opened, **the file was not deleted** | no | A | 02 |
| File dragged onto My Documents on the desktop | mouse | the folder opened, nothing moved | no | A | 02 |
| File dragged from Explorer to the desktop | mouse | copied; Windows 2000 moves it on the same drive (Ctrl copies) | no | B | 02 |
| Folder pasted into itself | Ctrl+C, Ctrl+V | nothing at all | shell32 6262/6269 "The destination folder is ..." | B | 02 |
| `explorer E:` for a drive that is not open yet, or `Z:` | command | "C:\Documents and Settings\...\E: is not accessible" | no | B | 02 |
| D: in the live session | Explorer | "does not contain a recognized file system" (it is the disc Windows runs from) | live only | C | open |
| Hung program, closed with X | SIGSTOP | End Program box | yes | OK | - |
| **Hung program, closed with Alt+F4** | SIGSTOP | **nothing, for ever** | no | A | 08 |
| Program crashes | SIGSEGV | the window vanishes without a word | Windows 2000: "Program Error" box | B | open |
| Program ends for lack of memory | memory limit | the same | no | B | open |
| Lock, wrong password, unlock, unlock with another user | paneless-lock | Windows 2000 texts; the pointer was the black X of a bare X server | pointer no | B | 07 |
| **Password must be changed at next logon, or has expired** | chage -d 0 | **the logon dialog stays grey for ever; the user cannot get in and nobody else either** (same code in the unlock screen) | no | A | 07 |
| Account expired | chage -E 0 | "Your account has expired; please contact your system administrator." | almost msgina 1584 | OK | - |
| Password expires in N days | - | not triggered; Windows 2000 asks "Do you want to change it now?" | - | C | open |
| Second user, first logon | new account | Loading your personal settings, Getting Started, icons in order | yes | OK | - |
| Date 400 days ahead and back | date -s | nothing | yes | OK | - |
| Two keyboard layouts, left Alt+Shift | xfconf, keys | switches; kept after lock and unlock; no "EN" sign on the taskbar | sign missing | C | open |
| Console logon (Ctrl+Alt+F3), wrong and right | typed | "Microsoft Windows 2000 [Version 5.00.2195]", "WIN2K-PRO login:", no Ubuntu greeting; then a bash prompt | text console | C | open |
| Boot, live | QEMU | boot menu, splash, Please wait | yes | OK | - |
| Emergency mode | systemctl emergency | "You are in emergency mode ... journalctl -xb" | only when the system cannot start; no Linux name | C | open on purpose |
| Narrator | started | Microsoft Narrator | yes | OK | - |
| Shut Down box | Alt+F4 on the desktop, Enter | the VM switched itself off | yes | OK | - |

Not triggered: real Wi-Fi password prompt and captive portal (no Wi-Fi card; the prompt was checked in popups/ with a mock, no program in
the image reacts to a portal), real Bluetooth, real second monitor, real SMB/SFTP server, SSH password box, copying onto a read-only disc,
disk check at boot, failed boot and disk encryption at boot (they need an installed system), broken package database, Windows
printer events (printnet), log off and power button (logoff).

## Summary

### Patches (project folder, `patch -p1`; no fuzz on the tree of 23 December, also together with scan-programs 01-15, printnet 05-09, setup 01-03)
| No. | What |
|---|---|
| 01 | administrator password box: plain Windows words for all 269 system messages; an unknown message stays as it is |
| 02 | Explorer: drops on desktop icons, move to the desktop, paste into itself, unformatted, encrypted and pulled-out drives, `E:` |
| 03 | notices and GPG password box: words |
| 04 | passwords for discs and network folders, unknown server, busy drive: Windows boxes, served by paneless-tray |
| 05 | damaged package: standard text instead of a Python error |
| 06 | five rare file types that scan-programs 03 does not have |
| 07 | password that must be changed: Change Password at logon and unlock; no frozen logon dialog; pointer |
| 08 | Alt+F4 on a hung program brings the End Program box |

### New files (`rootfs/`)
- `usr/lib/paneless/pkginstall/polkit_words.py` (01), module pkginstall
- `usr/local/lib/paneless/popups/mountop.py` (04) and `newmonitor.py`, module popups
- `usr/local/bin/xfce4-display-settings` (mode 755), module popups: only `-m` is ours, everything else goes to /usr/bin
- `usr/local/lib/paneless/security/expiredpw.py` (07), module security
- `usr/local/bin/paneless-winkey` (mode 755, 08): **replaces** the binary in keys/rootfs, built from the patched source
- `libpaneless-prompt.so` in popups/ is still the old build. chroot-setup.sh builds it anew when gcc is there; rebuild the shipped one too.

### Fallbacks tested
- 07 without expiredpw.py: message instead of a frozen dialog. Cancel, wrong old password, two different new ones and a too short one all lead
  back to a usable dialog. Normal logon, unlock and wrong password still work.
- 04 with the tray not running: GTK's own window comes, nothing is lost.
- "Format now?" is offered only when udisks finds no signature, partition table, encryption or dependent device; default is No.

### Also tested for 02
Six files at once onto My Documents, the Recycle Bin and the desktop (moved, asked and deleted, moved); a file from a USB stick onto My
Documents and the desktop is copied and stays on the stick.

### Known limit of 07 (triggered)
After a password change **at logon** the store for saved passwords (login keyring) keeps the old password: it is open in that session, but
from the next logon on it is locked, and the first program that wants a saved password shows "Protected Storage", which needs the OLD
password. Nothing is lost. The PAM module does not update it because the user's keyring daemon is not running yet. A password change
inside the session (Ctrl+Alt+Del) was not retested here.

### Not tested
- everything in a newly built image (tested by copying the files into the running live system of final3.iso)
- "Yes" in Monitor Settings, and any of it with a real second screen

### Open, by weight
1. No box when a program crashes or is ended for lack of memory. It needs a crash handler started by the kernel as root, so it is a decision, not a patch.
2. Certificates (.cer, .p12) open in the GNOME viewer.
3. "EN" keyboard sign on the taskbar; password-expires-soon question; encrypted stick pulled out while open; found-new-hardware for
   phones and sound; StickyKeys question after five times Shift.
4. The saved-passwords store after a password change at logon (see the known limit of 07).
5. The lock and logon screens use the keyboard layout of the system, not the user's.
