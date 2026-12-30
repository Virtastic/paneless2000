# Fax, Phone Dialer, dialling rules, dial-up connections

Nothing dials, answers or listens until the owner adds a modem and asks for it. Fax receiving is off, as in Windows 2000.

## Merge
1. `qa/tools/merge-part.py qa/round22/telephony --write`. Base: the tree with `offline` and `power` merged, 2026-12-27 17:21. It reports one false conflict, `cpl2/.../telephon.py`: the file is rewritten and the tool picks
   too old a base, and with a conflict it writes nothing. So copy ours over the project's FIRST, then run the tool (round 20's `modems()` lives on as `cards()`). By hand: `patches/*.patch` (`patch -p1`) and the files in `patches/NEW-FILES.txt`.
2. Keep the execute bits: `usr/local/bin/*`, `usr/local/libexec/paneless-telephony-helper`, `usr/lib/paneless/fax/paneless-faxd`, `usr/lib/paneless/dialup/{paneless-dialup,ip-up}`, `usr/lib/cups/backend/panelessfax`.
3. `efax` into `PKG22`. `paneless-fax.service` stays disabled; D-Bus starts it on demand and the helper enables it once receiving is on.
4. `gtk-update-icon-cache /usr/share/icons/hicolor` (new `paneless-conn-modem`), `update-mime-database`, `update-desktop-database` (`.cov`, `tel:`).

## Other parts that change the same files (tried with `git merge-file`)
| Part | Files | How |
|---|---|---|
| `vpn` | `netconns, netconwiz, netprops, nm_backend` | conflicts: take the finished files in `with-vpn/` (made with vpn's files of 17:19; that part was still changing, `with-vpn/resolve.py` makes them again). Run in the machine with vpn's earlier files: dial-up connected, wizards and Properties opened; the last version only compiled and read. `shellfolders.py`, `services.tsv` merge by themselves |
| `netmeeting` | `help/contents.txt`, `paneless-startmenu` | conflicts: keep both blocks. `programs.txt` merges |
| `domain` | `services.tsv` | conflict: keep both blocks. `shellns.py`, `printadmin.py` merge |

## Parts
| Where | What |
|---|---|
| `cpl2/.../tapi.py`, `tapirules.py`, `telephon.py`, `modemprops.py` | locations, cards, dialling, modems: everything that dials uses `tapi` |
| `cpl2/.../fax*.py`, `usr/lib/paneless/fax/` | windows; `paneless-faxd` (user `uucp`, D-Bus) owns queue, line and archive in `/var/lib/paneless-fax` and checks who asks |
| `cpl2/.../dialup.py`, `usr/lib/paneless/dialup/` | NetworkManager plugin `org.paneless.Dialup`: dials, then pppd |
| `phonedial.py`, `appsnew/.../hypertrm.py` | Phone Dialer; calls in HyperTerminal |
| `paneless-telephony-helper`, its polkit action | the only way to change modems, fax devices and the Fax printer; JSON on standard input, password every time |
| `tests/` | `modemsim.py` (two modems and an exchange), `test_tapi.py` |

Known: efax takes the recipient's name on its command line, so other users of the computer can see it while a fax is being sent; the number they cannot see.

## Test after merging
1. Without a modem: Start > Programs > Accessories > Communications > Fax and Phone Dialer; Control Panel > Fax, Phone and Modem Options: all open and say what is missing. `systemctl is-enabled paneless-fax` = disabled.
2. `tests/test_tapi.py` (12 lines `ok`), Event Viewer still shows its logs, Network Connections, printer Properties.
3. With a printer "Fax" and nothing printed, no `faxsend --printed` process may appear again and again (fault found and mended on the last day).
4. `qa/smoke/every.py`, `arguments.py`, `buttons.py`: NOT run by me.

## How to turn it on
1. Plug in a USB fax modem. Control Panel > Phone and Modem Options: country and area code, then Modems > Add, password.
2. Control Panel > Fax > User Information: name and number. Advanced Options > Add a Fax Printer, password.
3. Send: Start > Programs > Accessories > Communications > Fax > Send Cover Page Fax, or print to "Fax".
4. Receive: Fax Service Management > Devices > Properties > Enable receive, password.
5. Dial-up: Network and Dial-up Connections > Make New Connection > Dial-up to private network.

## Updated machine
Same files; efax comes with the update. No printer, device or service is made or turned on. Restart after the update (D-Bus policy, NetworkManager plugin, Fax Monitor at logon). Taking the update
off (not tried): queue and archive in `/var/lib/paneless-fax` stay; delete the "Fax" printer first.
