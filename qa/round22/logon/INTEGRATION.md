# Logon: Ctrl+Alt+Del, logon message, password and lockout policy

Off in a fresh system: every screen, `/etc/pam.d` and `/etc/login.defs` are as before until the owner changes a setting.

## Merge
1. Where nobody else changed the file, copy `rootfs/<part>/rootfs/` over the same parts (or `patches/*.patch`, `patch -p1`; the two pictures and the two `*.wants` links are only under `rootfs/`), and `update/target/engine.py`.
2. Install `libpam-pwquality` (`packages.txt`) in `chroot-setup.sh` before the `updatesafe` block. Its own profile switches itself on; `34-account-policy` takes it out again (tried with apt, and with dpkg as the update does it).
   After the build `grep -r 'pwquality\|faillock\|pwhistory' /etc/pam.d` in the image must print nothing.
3. No new polkit action: everything goes through `paneless-lusrmgr-helper` (`policy`, `user-unlock`) and `paneless-admintools-helper` (`logon-setting`, `logon-message`, `clear-pagefile on|off`), password every time.

## Parts
| Where | What |
|---|---|
| `security/…/security/acctpolicy.py` | the only place that reads, checks and writes the policies; `show`, `check`, `repair`, `finish`, `off`. New files are checked, then moved in place; a change that was cut off is completed at the next start (`paneless-account-policy.service`) |
| `security/…/pam-configs/paneless-*` | five profiles for `pam-auth-update`, all "Default: no"; a missing module is skipped, never a refusal |
| `security/…` `lockscreen.py`, `changepw.py`, `expiredpw.py`, `expirywarn.py`, `Xsession.d/20paneless-password-expiry` | refusal texts, reminder before the password expires |
| `logon-browser/…/paneless-greeter.py`, `.css` | Welcome to Windows, Logon Help, logon message |
| `admintools/…` `snap_secpol.py`, `snap_events.py`, helper, `paneless-clear-pagefile` | Local Security Policy, logon events, page file |
| `toolsreal/…`, `cpl2/…/users.py`, `cmd/…/winnet` | Account is locked out, Users and Passwords > Advanced, `net accounts`, `net user` |
| `updatesafe/…/34-account-policy` | puts the rules right after a package change |
| `update/target/engine.py` | 2 lines: removing the update first runs `acctpolicy.py off`, so its rules do not outlive it |

## Neighbours
- `domain` ("Log on to:"): `paneless-greeter.py`. Changed here: `begin()`, `welcome`, `notice()`, `_key()` (Welcome part, Enter on a check box), `_build_logon` (name field, Cancel) and the refusal texts. The rows of the logon box did not move. Domain accounts must not run into `pam_faillock` before their own module: the profiles stand in front of `pam_unix`.
- `consoles` / Security Templates: read and write policies only through `acctpolicy.change({...})` / the helper's `policy`, never the files.
- `w2k.py` `message_box()`: a box with exactly Yes and No has a grey X and no Esc.

- Trial merge of 2026-12-27 (`git merge-file`, base = tree): `consoles` of round 21, `files`, `power` and `domain` change some of the same files; everything merges by itself except three places,
  and in each both sides stay: `changepw.py` with `domain` (`toonew` and `says:` branches; mine replaces MSG_POLICY by `acctpolicy.refusal()`), `paneless-lusrmgr-helper` with `files` (functions next to `efs()`), `paneless-admintools-helper` with `power` (constants). So merge three ways, never copy whole files over theirs.

## Test after merging (installed machine)
1. Fresh: logon as before. 2. `tests/interrupt.py 40` as root: 0 faults. 3. The steps below, a restart, wrong passwords up to the limit, wait, log on.
4. `qa/smoke/every.py` (run here with these files over release 20: no window failed). 5. Remove the update with the policies on: `/etc/pam.d` must be Ubuntu's. Only `acctpolicy.py off` and the removal of the files and of the package were tried here, not the whole wizard with the new `engine.py`.

## Turning it on (owner's guide)
1. Ctrl+Alt+Del before logon: Control Panel > Users and Passwords > Advanced > "Users must press Ctrl-Alt-Delete before logging on". On the Pixelbook: Ctrl+Alt+Backspace, or tap the box.
2. Everything else: Administrative Tools > Local Security Policy.
3. Rules for passwords: Account Policies > Password Policy. They count from the next change of a password; the maximum age counts at once for all accounts.
4. Lockout: Account Policies > Account Lockout Policy > Account lockout threshold; accept the suggested 30 minutes.
5. Locked out? Wait for the time to pass, restart, or let an administrator clear "Account is locked out" in Local Users and Groups. As a last way in: F8 > Safe Mode with Command Prompt, `python3 -I /usr/local/lib/paneless/security/acctpolicy.py off` (tried with every policy on).
6. Message before logon, name of the last user, Shutdown button, page file: Local Policies > Security Options.

## Updated instead of newly installed
Same files, same defaults. `/etc/lightdm/paneless-greeter.conf` is not touched, so logon settings that the owner changed stay. The package comes with the update file; existing passwords stay valid.

## Not verified
Pixelbook hardware (its keyboard's Ctrl+Alt+Backspace, finger and pen: tried with virtual devices only), removal through the update wizard.
