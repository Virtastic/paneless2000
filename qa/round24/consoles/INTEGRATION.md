# consoles: ODBC, auditing, Messenger, remote shutdown, Removable Storage, WMI Control, secedit, sfc

Everything is off in a fresh system. Nothing listens and nothing is recorded until the owner turns it on with the password.

## Merge
1. `qa/tools/merge-part.py qa/round24/consoles`: no conflict against today's tree (part `shell` included). `patches/*.patch` = the same for the changed files, against the tree.
2. `patches/chroot-setup.sh.patch` (packages in `PKG22`, recipe `38-odbc` after `37-vpn-services`, two units in the "would start by itself" check), `patches/update-engine.py.patch` (removing the update).
3. Icons: `gtk-update-icon-cache -f -t -q /usr/share/icons/Win2K` after the copy (the build does it; an update must too).
4. Keep the execute bits: `paneless-{sfc,odbc,audit}-helper`, `paneless-messenger`, `paneless-remote-shutdown`, `admintools/secedit.py`, `38-odbc`.
5. `qa/map/recount.py`: add `24/consoles` to `MERGED`.

## Parts
| Where | What |
|---|---|
| `cpl2/` `odbcad.py`, `odbcini.py`, `odbcrun.py`, `w2kwait.py`; `paneless-odbc-helper` (`org.paneless.odbc`) | Data Sources; user sources without, system sources with password; passwords of a source are never stored |
| `cpl2/` `dcomcnfg.py`, `syskey.py` | look only |
| `shellnet/` `auditing.py`, `auditpage.py`, `paneless-audit-helper` (`org.paneless.audit`), `paneless-audit.service` | Auditing page, kernel audit rules, events for the Security Log |
| `shellnet/` `paneless-share-helper`, `paneless-remote-shutdown`; `popups/` `remoteshut.py` | right "Force shutdown from a remote system"; box System Shutdown |
| `popups/` `paneless-messenger` (own user, one capability), `msgwatch.py`, `w2kmsg.py`; `admintools/` `sendmsg.py` | Messenger, `net send`, Send Console Message |
| `admintools/` `snap_removable.py`, `snap_wmi.py`, `secedit.py`, `farpc.py`; `cmd/` `paneless-sfc-helper` (`org.paneless.sfc`, takes no names) | consoles and commands |

## Turning on
1. Data sources: Administrative Tools > Data Sources (ODBC) > Add.
2. Messenger: Services > Messenger > Start (Automatic = after every start). Then `net send NAME text`, or Computer Management > Action > All Tasks > Send Console Message.
3. Auditing: Local Security Policy > Audit Policy > Audit object access; then file > Properties > Security > Advanced > Auditing > Add. Events: Event Viewer > Security Log.
4. Remote shutdown: Local Security Policy > User Rights Assignment > Force shutdown from a remote system > Add. From the other computer: Computer Management > Action > Connect to another computer, then Properties > Advanced > Startup and Recovery > Shut Down.

Messages carry no password, as in Windows 2000; only local networks get in, sender and address are always shown, 10 a minute at most.
Remote shutdown does not open port 445 in the firewall by itself, exactly like file sharing today.

## Test after merging (root, throw-away machine; each ends in about a minute)
`tests/audit.sh`, `tests/messenger.sh`, `tests/remote-shutdown.sh` (all lines PASS), `tests/odbc-helper.py` (25 of 25), `tests/secedit.sh`; `tests/tds-server.py` = a small SQL Server for the wizard's connection test.
Then `every.py`, and Security > Advanced of a file, because `shell` changes the same window.

## On an updated machine
- The new names in Start > Run (`odbcad32`, `ntmsmgr.msc`, `wmimgmt.msc`, `dcomcnfg`, `syskey`) work after the next logon: the Start menu reads the table once.
- After auditing is turned on, programs that already run are audited only after a restart; the window says so.
- Removing the update turns off auditing, Messenger and the remote shutdown right (tested by hand with all three on: no unit, port, rule or Samba line left). User data sources stay in `~/.odbc.ini`.

## Faults seen elsewhere (not repaired)
- `qa/smoke/buttons.py`, `press_no()`: looks for a question by its title, but GTK names it "Question"; a Yes/No box is never answered, the test ends the program and skips its other pages.
- `cpl2/` `w2kdlg.py`: read-only fields with a border are white, Windows 2000 paints them grey; multi-line read-only text without a border gets an etched frame (`auditpage.py` goes round both).
- `shellnet/` `security.py`: rows of the Permissions list are 20 px high, 16 in the original, so "Write" is cut off (`compare-auditing.png` shows the right height in the other window).
