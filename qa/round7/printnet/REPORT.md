# printnet: printer queue, Print Server Properties, VPN / broadband Properties

## Merge
1. Copy `rootfs/` (new files only, nothing is overwritten): `cpl2/{cupsipp,printqueue,printserver,netprops}.py`, `dlg/printui/*`, `dlg/rasdlg/*`.
2. `patch -p1` from the project folder, any order: `01-launcher`, `02-printing`, `03-explorer-folders`, `04-connections` (each file is in one patch only).
   Dry-run clean on 22 Dec 18:26. New commands: `paneless-cpl2 printqueue QUEUE | printserver [TAB] | netprops UUID`.
3. scan-programs' `tcpip.py`: the Networking tab starts `paneless-cpl2 tcpip UUID` as soon as that file exists, else the old editor.
   Both of us patch `paneless-cpl2` (APPLETS / FALLBACK): expect a small merge there.

No new sudoers, group, polkit rule or package.

## Tested in the VM (final3.iso; CUPS queues on a test backend, dummy profiles; screenshots in shots/)
Queue window: real jobs, live refresh, pause / resume / restart / cancel, Pause Printing, Use Printer Offline, Cancel All (Yes; box shown first),
priority, removing a schedule, second start brings the open window forward, right-click menu, opening from the Printers folder, CUPS stopped and
started again, printer removed, a user without print administration (other people's documents "Not Available", "Access is denied"), 2x scale.
Fixed on the way: Use Printer Offline while printing ended as "Paused" (window and folder). The folder's Cancel All now asks first (No and Yes tested).

Print Server Properties: paper sizes, ports, drivers, driver details from CUPS; Configure Port changed a TCP/IP printer's address; log events changed
LogLevel (warn -> info); log boxes grey for a user who may not read it; no printer / raw printer only; opened from File > Server Properties; 2x (Forms).

Connection Properties: PPTP host, redial, custom security, back to Typical, compression; broadband adapter and security; OpenVPN server. After every
save the stored profile was compared: only the edited values changed, saved password and unshown settings kept. Refused save, empty host, missing
connection. Opened from the folder, the Connect window and Internet Properties > Connections; 2x (General).
Fixed on the way: Connect wrote back the profile it had read before Properties changed it.

Fallbacks: a broken printqueue.py, printserver.py or netprops.py starts the old program. A PPTP profile with a setting we do not show (MTU) opens the
old editor. OpenVPN: Security > Settings opens the old editor (certificates).

## Not tested
A real printer; a real VPN or PPPoE connection (only a failing one); the password box for a user who is not a print administrator (seen: refusal,
from a shell outside the desktop session); Properties from the Status window; minimized window; column sorting; multi-selection; View > Status Bar;
Metric; `paneless-cpl2 tcpip` (not there yet).

## Grey, because the system has nothing behind it
Server Properties: add/delete port, bidirectional, add/remove/update driver, create/delete/save form, spool folder, beep, notify.
Document Properties: "Only from" (CUPS refuses it for a waiting document), Notify, To.
Connections: dial another first, taskbar icon, all Options except redial (redial is grey for broadband), script, Windows logon, EAP, SPAP, LCP, multi-link.

## Own choices, not confirmed by a real screenshot
None was found on the web. Layout and wording come from the CD's printui.dll / rasdlg.dll. Mine: column widths, the queue window's size, "Not Available",
driver version "Windows 2000" / environment "Intel" (labels, not CUPS data), spool folder shown under its Windows name, a few error sentences.
Saving a log setting restarts CUPS and makes cupsd.conf readable for administrators only (cupsctl does that).

## Still modern (not changed here)
- The printer icon in the notification area belongs to system-config-printer's applet; its own "Document Print Status" window was not replaced.
- Internet Properties > Connections > Add starts `nm-connection-editor --create`; `paneless-cpl2 netwizard` exists.
- File Print dialog > Find Printer starts system-config-printer (filedlg/.../printdlg.py 458).
- Direct cable connections and profiles named under Fallbacks open the old editor.

---

# Second round (patches 05-09, new files in rootfs2/)

`rootfs/` and patches 01-04 are the first round and are already merged. New files are only in `rootfs2/` (copy to shellfolders/rootfs):

- `usr/local/bin/paneless-printwatch` (755), `usr/lib/paneless/cpl2/printwatch.py`
- `etc/xdg/xdg-xubuntu/autostart/print-applet.desktop` (comes before the packaged file of the same name)
- `usr/share/paneless/cpl2/ico/explorer-102-16*.png`, `explorer-104-16*.png` (explorer.exe icons 102 and 104)

| patch | what |
|---|---|
| 05-printwatch-applet | `paneless-cpl2 printwatch` |
| 06-find-printer | Find Printer opens our wizard at its network search; the Print dialog's list is read again when the wizard closes |
| 07-print-dialog-children-theme | programs started from the Print dialog get GTK3_MODULES back (their message boxes were plain GTK) |
| 08-direct-connection | Properties of direct cable connections, and the mark that tells them from other connections |
| 09-queue-no-sort-arrow | no GTK arrow in the queue window's headers (printui.dll has no picture for one) |

## 1. Printer icon
Text, icons and menu from explorer.exe (string 516, icons 102/104, menu 207), the error box from localspl.dll (100, 101).
Double-click or "Open Active Printers" opens the queue window of every printer with own documents. The classes for new printers and
driver installation are system-config-printer's own, unchanged; only the windows behind their balloons are ours.

## 3. A bug found on the way
The wizard marked direct connections with `user.data`. NetworkManager on this system keeps profiles as netplan files, and those lose that
setting, so a direct connection vanished from the folder as soon as it was saved. The mark is now the start of `connection.stable-id`.
Connections made before this patch stay unmarked (nmcli or the old editor still shows them).

## 2. Find Printer
Not grey: it opens our Add Printer wizard at the network search, which is the real search of this system. When the wizard closes, the
Print dialog reads the printers again and selects the new one.

## Tested (final3.iso in the VM, test backends; shots 40-49)
- Icon, tooltip "4 document(s) pending for xubuntu", error icon, double-click, right-click menu, automatic start after a logon (only ours runs).
- Error box when a print fails, with CUPS set to retry, stop the printer or abort: Retry prints again, Cancel/Esc removes the document. No false box when a printer is paused by hand.
- Balloons: out of paper, low on toner, printer does not answer (after 60 s), document sent.
- Printer password: wrong one asks again, right one prints, "Save this password" works for the next document; not found in the CUPS logs or .xsession-errors.
- Fallback: with a broken printwatch.py, system-config-printer-applet starts as today.
- Find Printer from Notepad: search, "no printers were found", typed address, new printer selected afterwards.
- Direct connection: made with the wizard, shown in the folder, Properties from the folder and from Status, device changed with the other settings kept. A profile with 802.1X still opens the old editor.
- Queue window: minimize, sort both ways, multi-selection with Pause and Delete, View > Status Bar. Metric option. User without print rights: Cancel gives "Access is denied", the password pauses the printer.
- At 2x: tray icon, error box with Retry and Esc, password box, sent balloon, wizard, folder, direct connection Properties.

## Not tested
- A real printer, plugging one in (the new-printer balloons and their buttons), a printer really found by the network search.
- Domain (Kerberos) sign-in to a printer.
- At 2x: Find Printer, queue window, tray menu, and the rest of the list above that is not in the 2x line.

## Open
- TCP/IP Properties of a direct connection opens the old connection editor until tcpip.py of scan-programs is merged.
- The "Run As Other User" box shows polkit's own text with `/usr/sbin/cupsdisable`; scan-events/patches/01-polkit-words is meant for it, not checked together with it.
- The error box names the printer's address (for example socket://...) where Windows 2000 names the port.
- Memory: about 70-80 MB all the time; the original applet used 44 MB, plus an 82 MB service while printing.
