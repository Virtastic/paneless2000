# Domain: joining, logging on, using it

Samba's winbind (3 small packages; Samba itself is in the image). Until its owner joins a domain nothing of it runs, listens or stands in `/etc/pam.d`.

## Merge
1. `qa/tools/merge-part.py qa/round22/domain` (three ways, never copy whole files). Rebased on the tree of 2026-12-27 18:35: no conflict. `patches/` holds the same; the link in `sysinit.target.wants` is only under `rootfs/`.
2. New part `domain/`: in `build.sh` a line like the one of `shellnet`; in `chroot-setup.sh` `cp -a "$S/domain/rootfs/." /` after `security`, `shellnet`, `toolsreal` and before `PKG22` (new files only).
3. `PKG22`: `winbind libnss-winbind libpam-winbind`; after the loop `sh /usr/lib/paneless/reapply.d/33-domain apply || [ $? = 10 ]`. Add `winbind` to the `grep` over `/etc/pam.d` below it: it must print nothing.
4. Modes: `/usr/lib/cups/backend/paneless-domain` is **0700 root** (else CUPS runs it without rights and printing with a ticket fails); recipe 33 repairs it.
5. `MERGED` in `qa/map/recount.py`; `services.tsv` has the three new units.

## Parts
| Where | What |
|---|---|
| `domain/…/libexec/paneless-domain-helper` | the only root part (polkit `org.paneless.domain.helper`, password every time, JSON on standard input): join, leave, access levels, group members, delete a profile. Every change is written to a journal with the old files first: a power cut undoes a join and finishes a leave (`paneless-domain-boot.service`, before the logon box) |
| `domain/…/domain/` | `w2kdomain.py` (state, accounts, errors in Windows' words), `domainlogon.py` (logon box), `domainsession.py`, `domainnet.py` |
| `paneless-domain-admins`, `/etc/polkit-1/rules.d/40-paneless-domain.rules` | the rule is written by joining and removed by leaving: the password box names the members of `sudo` as before, but waits 2 s at most for names of the domain (without it: up to a minute when the controller has just gone). Never more people than `sudo` holds; no answer = Ubuntu's own rule |
| `paneless-domain-watch.service` | runs only with winbind; kills it when it does not answer for 40 s, so that it can never hold up a logon |
| `pam-configs/paneless-domain` | own profile, on only while joined; `pam_localuser` in front: local accounts never ask the domain; a missing module is skipped |
| `cplreal` `netid.py`, `sysdm.py`, `domain` `netidwiz.py`, `domainusers.py`, `cpl2` `users.py`, `runas.py` | windows |
| `shellnet` `aclui.py`, `security.py`, share helper; `toolsreal` | domain accounts in permissions, shares, groups |
| `shellfolders` `printadmin.py`, CUPS backend `paneless-domain` | domain printer with the user's own ticket |
| `pkginstall` `paneless-polkit-agent` | with a lockout threshold the box asks first and PAM starts after OK: until now Cancel counted as a wrong password of the preselected administrator (fault with `logon`'s policy alone, too) |
| `security` `paneless-password-*` profiles | `pam_localuser` in front: this computer's password rules are not asked of domain users |
| `wine`, `winapps`, `sounds`, `envvars.py` ... | one line each: `KESTREL\ann` is `ann` |
| `update/target/engine.py` | 2 lines: removing the update first puts a member back into its workgroup |

## Decisions
- A domain user is `DOMAIN\name` for the system, his folder `C:\home\name.DOMAIN` (0700): never the folder of a local user of the same name. Numbers from 1000000, kept after leaving, so files keep their owner.
- A short domain name is shown in full with its controller, Yes/No, before a password is sent; the helper takes full names only, and only Kerberos.
- Domain Admins administer this computer after joining, as in Windows, but each must have logged on here once before he can answer the password box (the last 10 are kept in `sudo`); who else may do what is set in Users and Passwords or Local Users and Groups.
- Logon script and home drive run in the user's session with his own rights (`.bat`/`.cmd` in the Command Prompt); nothing from the domain runs as root.
- Group policy applied: last user name, Ctrl+Alt+Del, Shutdown button, logon message, password reminder, number of cached logons. **Not** applied: account, audit and user-rights policies, restricted groups, registry policies
  (Administrative Templates), software installation, folder redirection, startup/shutdown scripts, IP security, Internet Explorer maintenance, loopback, WMI filters; also no roaming profiles, no Directory in My Network Places, no remote shutdown.

## Test after merging (installed machine)
1. Unjoined: `33-domain check` prints nothing, `systemctl is-active winbind` = inactive, `every.py`. 2. Join a Samba controller, restart, log on as domain and as local user, unlock, Run As.
3. Controller off: both again. 4. Leave, restart: `/etc/pam.d`, nsswitch.conf, smb.conf as before. 5. Remove the update while joined (tried with a made-up update and the real wizard).

Tests: `python3 -I tests/helper.py` and `tests/pam.py` (here, change nothing); in a joined test machine `ask-time.py`, `module-gone.sh`, `this-computer.sh`, `made-up-update.py`.

## Turning it on (owner's guide)
1. The network must use the domain's DNS server: TCP/IP Properties. The clock must be about right.
2. My Computer > Properties > Network Identification > Properties... > Domain, type its name, OK (or Network ID: the wizard, which also adds a user).
3. Type this computer's administrator password, then an account of the domain that may join computers. "Welcome to the ... domain." Restart.
4. Log On to Windows > Options >>: choose the domain or "(this computer)" in "Log on to:". Local accounts keep working, always.
5. Leave: the same window > Workgroup. Folders of domain users stay in C:\home; delete them in User Profiles before leaving.
6. Last way in: F8 > Safe Mode with Command Prompt, `python3 -I /usr/local/libexec/paneless-domain-helper --leave` (tried as root on a running system, not from Safe Mode).

## Updated instead of newly installed
Same files, same packages through the update file; they ask nothing, and recipe 33 switches them off again in the same run (tried with dpkg and `SYSTEMD_OFFLINE=1`). Nothing changes until the owner joins.
