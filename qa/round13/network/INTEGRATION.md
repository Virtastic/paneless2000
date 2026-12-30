# network: how to merge

Copy every file of `rootfs-changes/MODULE/rootfs/PATH` over `MODULE/rootfs/PATH` (whole files, modes as they are). Any order; no patch, no package,
no polkit rule, no sudoers line, no change to a build script. The originals were last changed on December 24, 13:48 or earlier (`paneless-console`,
`netid.py`): if another area has changed one of them since, merge by `diff`.

| Module | File | What |
|---|---|---|
| network | `usr/lib/paneless/network/panelessnet/status.py` | Status window from netshell.dll 1801 on the `w2kdlg.py` kit. `open_properties`, `toggle_enabled` and `find` are as before (Explorer and the tray import them). The kit is loaded only when the window opens. The old `DetailsDialog`, which nothing could open, is gone |
| network | `.../panelessnet/nm_backend.py` | `address_age()`: the connection's age from the kernel (when the address was set), so the duration is right also when the window or the tray starts later |
| network | `.../panelessnet/common.py` | `fmt_speed_kbit()` counts and cuts as netshell.dll does ("100.0 Mbps", "0 bps"); the tray's tip uses it too |
| network (new) | `usr/share/paneless/cpl2/dlg/netshell/DIALOG_1801.txt`, `strings.txt` | template and texts of the CD, text only. The folder `dlg/netshell` also comes from tray/ (16004) and shellnet/ (16005): other file names, but check that no other area brings a `strings.txt` there |
| cplreal | `usr/lib/paneless/cpl2/netid.py` | cancelled or refused password question: "The following error occurred attempting to ...: Access is denied.", the window stays open |
| cplreal | `usr/lib/paneless/cpl2/envvars.py` | columns as sysdm.cpl sets them (0.3 of the list, the rest less a scroll bar's width), lines of 14 px, grey bar in the list without the keyboard; a cancelled password question says so here too |
| cmd | `usr/local/bin/paneless-console` | the taskbar button's menu opened below the edge of the screen: Edit, Defaults and Properties could not be reached. It now opens upwards, at 1x and 2x |

Not changed, because measured and right: `tray` `connprops.py` (netshell 16004), `shellfolders` `tcpip.py` (netcfgx 2323, 2308, 2322, 2324, 2327, 2304,
2305, 2309, 2310).

## Watch out
- The Status window must keep `main=False`: the tray shows it inside its own process.
- "Signal Strength" is no part of the CD's window (Windows 2000 had no such line). It was there before and stays: everything below moves down by
  12 dialog units, the window keeps its size.
- The menu of a GtkMenu that is not yet open has the height 0, and the root window's height is not divided at 2x. Both were the fault in the console.

## Open: Command Prompt, minimized
Its taskbar button then shows the window manager's own menu, without the three entries. `animations/marco/1013_paneless-own-system-menu.patch` decides
that: `if (window->minimized || window->unmanaging) return FALSE;`. It takes a rebuilt marco without `window->minimized ||`, and in `popup_system_menu()`
Restore enabled, Move, Size and Minimize greyed while the window is minimized. Not built and not tried.

## Test after the build
1. Double-click the network icon beside the clock, and Local Area Connection in Network and Dial-up Connections: 341x344, the duration goes on from the
   logon, packets as in `/sys/class/net/*/statistics`. Properties opens; Disable closes the window; Enable from the folder.
2. Wi-Fi: the same with Signal Strength. Without hardware: `modprobe mac80211_hwsim radios=2`, a hotspot on wlan1, connect wlan0.
3. System Properties > Network Identification > Properties: new name, OK, Cancel in the password box: "Access is denied.", window still open. The same with
   another workgroup.
4. System Properties > Advanced > Environment Variables: the value column ends 16 px before the edge, no scroll bar below.
5. Command Prompt: right-click its taskbar button; Edit > Select All, Defaults, Properties. Once at 2x.
