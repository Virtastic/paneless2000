# Scan "traces": what gives away Linux (final2.iso, live session, 1280x800, 22 Dec 2026)

No A finding. "2x" = seen twice, "1x" = seen once. "mem" = the Windows 2000 behaviour is from memory, not compared with a reference picture.

| Rank | How to reach it | What happens | Windows 2000 (mem) | Screenshot | File | Fix |
|---|---|---|---|---|---|---|
| B | Open a damaged picture in Paint | "org.gnome.glycin ... main.rs:328", stderr text, /home path | "Paint cannot read this file." | shots/p-bad.png, after: f-paint.png | mspaint.py, filetools.py | 04, tested |
| B | Open a damaged .zip / .iso / .tar.gz | Untitled box "Command Line Output" with raw tool text and /home paths, very large icon | Titled message box | g-engrampa.png, after: h-engrampa.png | paneless-gtk3app.c, build_l10n.py | 06, tested |
| B | Double-click a damaged .exe or .msi (2x) | "Please wait" goes away, nothing else is shown | "... is not a valid Win32 application." / Windows Installer box | after: g-b.png | paneless-wine | 05, tested |
| B | Open \\nohost\share | Title "/", "The specified location is not mounted" | "The network path was not found." | run-_nohost_share.png, after: f-unc.png | explorer.py, shellns.py | 04, tested |
| B | Unplug a drive that is open, F5 | "Error opening directory '/mnt/usbx': ..." | "... is not accessible." and the reason | j-unplug.png, after: m-unplug.png | explorer.py | 04, tested |
| B | Save on a full disk; open a protected file in WordPad; other programs | "No space left on device", "Permission denied" | "There is not enough space on the disk.", "Access is denied." | n-full0.png, w-denied.png, after: g-wordpad.png | glibc and GLib message catalogs | syserr/, 04, tested |
| B | Internet Explorer without network | "Looks like there's a problem with your internet connection ... Wi-Fi" | "The page cannot be displayed" | i-ie.png, after: m-ie.png | netError.ftl | 07, tested |
| B | ping without network | No reply lines, "Sent = 0" | 4x "Destination host unreachable." | i-cmd.png, after: m-ping.png | wincmd | 07, tested |
| B | Open a damaged .pdf | Title "Atril Document Viewer", pink modern bar with "application/octet-stream" | Titled message box | g-atril.png, after: n-atril.png | atril.desktop | one line, see below; the bar stays |
| B | Double-click a shortcut whose program is gone (1x) | Nothing | "Missing Shortcut" box | none | explorer.py, launch_desktop | none |
| B | Outlook Express dialogs | Texts name "Thunderbird" (found in files, not seen live) | "Outlook Express" | none | oedialogs/*.mjs | 02, not tested live |
| B/C | Open a damaged .ttf | Shows a sample in another font as if the file was good (untrue) | "... is not a valid font file." | u-q.png | font viewer | none |
| B/C | A program crashes (Notepad, Calculator) | Window goes away, no box | "Application Error" box | none | none | none |
| C | cmd: runas | "not recognized as an internal or external command" | runas.exe exists | j-runas.png | wincmd | none |
| C | Device Manager, Driver tab; Notepad help | "Linux kernel" as provider and signer; "Linux programs expect" (found in files) | | none | devices.py, notepad.htm | 03, not tested live |
| C | Log on at a text console / Safe Mode | Ubuntu greeting (found in files) | | none | /etc/update-motd.d/00-header, 10-help-text | none; suggestion: chmod -x on these two, keep /etc/legal |
| C | Address bar and other programs | C:\Documents and Settings\xubuntu in Explorer, C:\home\xubuntu in Notepad, Paint and cmd | one path | j-names (not kept) | | owner's decision |
| C | Run box: xterm, thunar | Linux shell "xubuntu@WIN2K-PRO", Thunar with /home/xubuntu/ | | none | | none, only if typed |
| C | Delete a folder on a read-only disk | "The file 'sub' cannot be moved" for a folder | "folder" | none | explorer.py | none |
| C | Save as "con" in Notepad | Accepted | Reserved name is refused | none | filetools.py | none |

## Merging

- All patches in patches/ apply with `patch -p1` to the project as it was at 16:24.
- 04 also needs syserr/ (copy `syserr/rootfs/.` over `/`), and 08 belongs with syserr/: netdrive.py looks for English error words, which syserr/ changes. 08 was compiled, not run.
- 06 needs the built files in bin/ (`libpaneless-gtk3app.so`, `engrampa.mo`) or a rebuild with linuxapps/tools. The box for archives was tested with the build before the last one; the last one only adds a line for atril.
- Atril title: neither rule for it in 06 worked. What worked in the guest: `sed -i 's/^Name=Atril Document Viewer$/Name=Document Viewer/' /usr/share/applications/atril.desktop`. Add this to chroot-setup; the two atril title lines in 06 can go.
- 03 sets the driver provider to "Windows 2000" where the driver names no author. That is not strictly true; "Not available" is the honest alternative. The other help texts that 03 had were already changed in the project, so they were taken out.

## Looked right

Notepad (protected, missing, read-only files, bad names), Run box with unknown names, damaged .deb, .mp3 and .avi, unknown file type, protected folders, printing without a printer, End Program for a hung program, Windows Update without network, ipconfig and tracert without network, red X in the tray, long and odd file names, boot and F8 menu texts (files), /etc/issue, desktop and panel come back by themselves after a crash.

Not faults: an earlier hung-program try without a box (closed by wmctrl, not by a click), and two Windows Update scans that did nothing (my click missed the link).

## Not covered

Wrong passwords (pkexec showed no prompt in the live session), low battery, two copies of a program, Ctrl+Alt+Del, F8 and text consoles live, a real USB drive (a tmpfs mount was used), tooltips and notifications beyond the empty desktop, the wrong date beyond two unread pictures, the installed system, 2x scale. The machine ran 50 minutes, 5 more than allowed.
