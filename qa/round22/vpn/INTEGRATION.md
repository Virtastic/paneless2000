# VPN: L2TP/IPSec, WireGuard, Incoming Connections, wireless hotspot

Nothing listens and nothing changes until the owner makes a connection or the Incoming Connections icon.

## Merge
1. Copy `rootfs/<part>/rootfs/` over the same parts, or `patches/*.patch` (`patch -p1`) plus the files of `patches/NEW-FILES.txt`. Keep the execute bits of `usr/local/libexec/paneless-ras*`.
2. Packages, all named (otherwise apt may take `go-l2tp` for `xl2tpd`): `xl2tpd strongswan-starter strongswan-swanctl libstrongswan-standard-plugins` in `PKG22` of `chroot-setup.sh`; then
   `systemctl disable xl2tpd.service strongswan-starter.service` (image and update). `paneless-ras.service` stays disabled; its helper turns it on. **Not `network-manager-l2tp`, see below.**
3. `gtk-update-icon-cache /usr/share/icons/hicolor` (new `paneless-conn-incoming`, `paneless-conn-caller`).
4. `pam-auth-update` need not run: the profile `paneless-ras` is "Default: no" and only used while the icon exists (one optional line in `common-password`).
5. Update of an installed machine: the same, then restart of `paneless-nettray` (or log off). Removing the update: `patches/update-engine.py.patch` (`paneless-ras-helper off`).
6. `netconns, netconwiz, netprops, nm_backend` contain telephony's changes (its `with-vpn/resolve.py`); `merge-part.py` reports no CONFLICT. `rasdlg/strings.txt` is shown as BINARY: the tree's file plus our lines.

## Parts
| Where | What |
|---|---|
| `shellnet/…/ras/rascore.py`, `libexec/paneless-rasd*`, `paneless-ras.service` | the server: strongSwan and xl2tpd with own files in `/run/paneless-ras`, own nft table `paneless_ras`, ufw rules only if ufw is on |
| `shellnet/…/libexec/paneless-ras-helper`, `org.paneless.ras.policy` | the only way to change it (JSON on stdin: set, delete, rename, disconnect), password every time |
| `shellnet/…/cpl2/ics.py`, `tray/…/cpl2/connprops.py` | Sharing page, hotspot |
| `shellfolders/…/cpl2/` `netconns, netconwiz, netprops, dialer, incoming, ipsecset, ipsecuse, rasconf` | windows |
| `shellfolders/…/paneless-explorer/shellfolders.py`, `network/…/panelessnet/*` | folder, tray, Status |
| `admintools/…` `services.tsv`, `procnames.py` | names of the services and processes; `logon` and `power` of this round change `services.tsv` too, in other lines |

## How callers' passwords are checked
MS-CHAP v2 needs the NT hash, which Linux does not keep. It is made when a user is ticked and types the logon password (checked through PAM), lies in `/etc/paneless/ras/passwords.json` (root, 0600), counts
only while the account's password is the same, and is renewed when the user changes it. PAP straight through PAM is accepted only inside IPSec and only if "Require all users to secure their passwords and data" is cleared.
Every call asks the account rules first (pam_acct_mgmt, `acctpolicy.py`): disabled, expired, locked out, "must change" and too old passwords are refused. Wrong passwords have their own counter
(`/etc/paneless/ras/tries.json`, root): 3 free, then pauses of 15 s growing to 30 minutes, for calls only; own PAM file `/etc/pam.d/paneless-ras` without faillock, so callers cannot lock the local logon. An NT hash is weaker than Ubuntu's yescrypt hash if root's files are stolen; it is removed with the tick or the icon.

## Left out: dialling by L2TP (a hole in Ubuntu's plugin)
`network-manager-l2tp` 1.52.0-2 writes values of a connection unchecked into files that strongSwan and pppd read as root, and NetworkManager lets a logged-on user add a connection without a password. Shown in the test machine:
a line break in `ipsec-ike` became a line of its own in `ipsec.conf`, one in `mtu` an option of its own in `ppp-options`. So a program of the user could probably become root (not carried through). Our windows refuse such
values, other programs can go round them. Without the package the wizard and Properties offer no L2TP and no "Automatic" (tested), Incoming Connections work (tested). The windows are ready: once the plugin is safe (or has an
AppArmor profile that also covers its pppd), installing it is enough. `zz-paneless-no-scripts.conf` switches strongSwan's script plugin off in any case.

## Test after merging
0. `python3 -B tests/run.py [TREE]` as root in a test machine (33 tests).
1. Fresh: `ss -lunp` without 500, 4500, 1701; both package services disabled. 2. Wizard: VPN offers PPTP, OpenVPN, WireGuard, not L2TP. 3. Steps below; call from a second computer;
restart; delete the icon; `ss -lunp`, `nft list tables`, `/etc/pam.d/common-password`. 4. Old PPTP and OpenVPN connections. 5. `qa/smoke/every.py`, `arguments.py`, `buttons.py`.

## Turning it on (owner's guide)
1. Dial: Network and Dial-up Connections > Make New Connection > Connect to a private network through the Internet; type of server.
2. Be called: Make New Connection > Accept incoming connections > Allow virtual private connections; IPSec Settings: a preshared key of at least 20 characters; tick the users and type their logon passwords.
3. A router in front must pass UDP 500 and 4500 to this computer. Callers use type L2TP, the key, and the user's name and password.
4. "Allow callers to access my local area network" (Networking > TCP/IP) is ticked as in Windows 2000: clear it if callers shall reach only this computer.
5. Off: delete the icon. 6. WireGuard: type WireGuard and the .conf file of the server. 7. Hotspot: Properties of the connection to the Internet (cable) > Sharing > Enable, For local network: Wireless Network Connection; name and key.

## Known limits
- If the plugin is installed one day: "Automatic" with a preshared key never goes on to PPTP (unlike the original); without a key it is PPTP, as before.
- Who knows the preshared key and a user name can keep that user from calling in for up to 30 minutes at a time, not from logging on. Certificates only from an own root authority, never a public one.
- Two computers that call each other at the same moment: the second call is refused until the first has ended. If this computer is already dialled out by L2TP when the icon is made, the server listens after hanging up.
- Hotspot guests are isolated (`ap-isolation`; tested with two simulated guests). They could still reach each other by deliberately sending through this computer's address.
- One caller at a time, as in Windows 2000 Professional. "Automatically using DHCP" hands out 192.168.120.x (or the next free one) behind this computer's address, not addresses of the house's router.
- While this computer dials out by L2TP itself, its own server pauses up to 15 seconds and a caller is cut off (both use one strongSwan).
- Certificates for dialled L2TP connections are greyed. They would need `/run/NetworkManager/cert/* r,` in `/etc/apparmor.d/local/usr.lib.ipsec.charon`; that loosens a protection: owner's decision, untested.
- If the owner turns ufw on, sharing and hotspot need DHCP and DNS (UDP 67, 53) allowed by himself, as before. "What's This?" says "No Help topic" in these windows, as in all connection windows of the tree.

## Not verified
Pixelbook hardware: hotspot with its real wireless card, sleep and wake with a VPN up (the test machine hangs in real sleep; a server frozen for 100 seconds was used instead). Callers with real Windows, Android or Apple systems.
