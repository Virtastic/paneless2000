# print (round 26): printers, TCP/IP filtering, network cards, VPN, newer Windows, offline

## Files
Whole files under `rootfs/<part>/rootfs/...`, a patch for each changed one in `patches/` (`patch -p1` from the top, dry run clean).
Order: `shellnet`, `shellfolders`, `tray`, `admintools`, `offline`, `popups`, then `chroot-setup.sh.patch`, `update-engine.py.patch`.
- New programs with rights: `paneless-tcpfilter-helper`, `paneless-print-helper`, `paneless-adapter-helper` (own polkit action each, `auth_admin`),
  `paneless-printhours`, `paneless-wsdd` (no request from anybody; root only).
- Units: `paneless-tcpfilter.service`, `paneless-printhours.service/.path` are enabled in chroot-setup.sh and do nothing until something is set.
  `paneless-printhours.timer` is never enabled (the program starts it). `paneless-wsdd.service` stays off; the sharing helper turns it on.
- `services.tsv` has the three names. Package: `wsdd` (packages.txt), added to PKG22.
- `glib-compile-schemas` must run after `97_paneless-nearme.gschema.override` is copied.

## What also others change
In this round too: `paneless-share-helper` (cmd, policy), `services.tsv` (cmd, consoles, explorer, policy), `snap_devmgr.py` (consoles),
`printqueue.py` and `tcpip.py` (access), `offline/ui.py`, `engine.py` (policy). Merge three-way; here they are a few lines each except
`printqueue.py`, `printadmin.py` and `tcpip.py`.

## Test after merging
1. Printer Properties > Security: remove Everyone, add a user, OK, close the password question: `cupsd.conf` unchanged. Again with password:
   the user prints, another one gets "Not allowed to print."
2. Advanced: "Available from" two minutes from now: a page waits and prints at that minute.
3. TCP/IP > Advanced > Options > TCP/IP filtering > Permit Only, TCP 80: `nft list table inet paneless_filter`; restart: still there; web pages open.
4. Local Area Connection > Configure: Properties of the card alone, with Advanced; `ethtool` shows a change, also after a restart.
5. VPN > Networking > TCP/IP > Advanced: untick the gateway, OK twice: `nmcli -g ipv4.never-default,ipv6.never-default con show NAME`.
6. Share a folder: `systemctl is-active paneless-wsdd`; end sharing: inactive, `ss -ulnp | grep 3702` empty.
7. A share nobody opened > Make Available Offline.
On the Pixelbook only: Wi-Fi card's Advanced page (power saving, wake), and a Windows 10/11 computer that looks at its network folder.

## How to use
- Who may print: Start > Settings > Printers > right-click > Properties > Security.
- Printer hours: the same window > Advanced. One document: open the queue, double-click it, Schedule.
- Ports: Network and Dial-up Connections > connection > Properties > TCP/IP > Properties > Advanced > Options > TCP/IP filtering > Properties.
  Wrong setting: the same window, "Enable TCP/IP Filtering" off. It works without a network.
- Network card: connection > Properties > Configure.

## On an updated machine
Nothing behaves differently until something is set. Exception by design: a computer that already shares folders becomes visible to newer
Windows only after its next change of a share. "Shared as" now says "Not shared" for queues that were never reachable; it was wrong before.
When the update is removed, `undo_run` calls `off` of all five programs: filter gone, printers open and back to CUPS' own policies, wsdd and its
firewall lines gone, the card's kept settings forgotten. The lists of who may print (CUPS' own) stay: nothing opens a printer by itself.

## Known limits
- CUPS knows no "Manage Printers" per person: grey, administrators only. Everyone allowed + a person refused works; Everyone removed + a person
  refused has no form in CUPS and is said. Restarting for a new policy takes CUPS about 6 seconds.
- A document released on the command line, or sent with a named hold time such as `night`, prints outside its own hours (not outside the printer's).
- A printer that is printing at the end of its hours finishes that document.
- VPN without the default gateway: NetworkManager asks the VPN's DNS server only for names of the suffix on the DNS page.
- The tick "Client" on a VPN and "Register this connection's addresses" stay as they were.
