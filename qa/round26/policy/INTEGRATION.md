# Round 26, policy: Group Policy, scripts, audit policy, user rights

`rootfs/<part>/rootfs/...` whole, `update/target/engine.py`, `patches/` one each (`patch -p1`), rebased on the project of 29 December, 13:25 (after `consoles`, `print`, `browser`). No new packages.

## Files
- **The one reader**: `cpl2` `dist-packages/paneless_policy.py`; `admintools` `policy.py` only passes on to it; the C modules use `paneless-policy.h` (two equal copies, `deskmenu/` and `taskbar3/`). Damaged files count as "not configured".
- **What can be set**: `admintools` `policies.json` (97), made by `tools/make_policies.py` from the CD's .adm files. A policy nobody reads does not belong in it.
- **Store**: `/etc/paneless/policies.json` (everybody; `M:` = Computer Configuration), `/etc/paneless/policies.d/<uid>` (HKCU of one user, owned by root). Computer beats User, everybody beats the own file.
- **Scripts**: `gpscripts.py`, units `paneless-{startup,shutdown}-scripts`, `/etc/paneless/GroupPolicy`. **Rights**: `security/secrights.py`, unit `paneless-rights`, PAM profile `paneless-logon-rights`, `/etc/paneless/rights.json`. **Audit**: `/etc/paneless/audit-categories.json`.
- Shared with others: helpers (admintools, share, audit), `acctpolicy.py`, `services.tsv`, `snap_secpol.py`, `snap_events.py`, `explorer.py`, `model.py`, `shellns.py`, `shellfolders.py`, `cmdlang`, `wintools`, `engine.py`.

## Merging and build
1. `qa/tools/merge-part.py qa/round26/policy`: no conflict at 13:25. In `snap_events.py` the audit filter sits in `Reader.__iter__`, and `FIELDS` needs `W2K_IMAGE` and `W2K_PARENT`: keep both.
2. Build `libpaneless-deskmenu.so` and `libpaneless-taskbar.so` again (`tools/build-c.sh`); mine were built with the `paneless-exts.h` of 29 December. `libpaneless-toolbar.so` is not mine.
3. 755: the helpers, `gpscripts.py`, `paneless-*` programs. The `multi-user.target.wants` links are links. `paneless-logon-rights` (pam-configs) has "Default: no": never enable it in the image.
4. Add `26/policy` to `MERGED` in `qa/map/recount.py`.

## Hiding is no protection
As in Windows, NoDrives, NoRun, RestrictRun, DisallowRun, DisableCMD and the Control Panel policies only take things out of our own programs. A user with a terminal or another program still gets there. Real protection: user rights, file permissions, the password questions.

## Turning it on, step by step
1. Start > Run > `gpedit.msc`; User Configuration or Computer Configuration > Administrative Templates.
2. Double-click a policy, Enabled, OK, an administrator's password. It works at once; some say that a new logon is needed.
3. Scripts: Windows Settings > Scripts > Startup > Add; Show Files opens the folder. .bat and .cmd; at Logon and Logoff also .exe. Removing a script leaves its file in the folder.
4. `secpol.msc` > Local Policies: Audit Policy, User Rights Assignment.
5. Locked yourself out of a window: Safe Mode asks for an administrator and reads no logon right; delete `/etc/paneless/policies.json` or `rights.json`.

## An updated machine
Nothing changes until its owner sets something: no rule, PAM line or unit does anything without its file (`ConditionPathExists`). Policies set before keep their names and values. Removing the update: `secrights.py off` runs first, the audit helper as before; the script units end with their files. `/etc/paneless/GroupPolicy`, `policies.d` stay behind and are read by nothing.

## Test after merging
1. gpedit: enable "Remove Run menu from Start Menu", cancel the password (nothing written), accept (Run gone); regedit `NoRun`=1 in HKCU and HKLM does the same.
2. secpol: put a second user into "Deny logon locally": refused at the logon screen, `sudo` and the administrator unaffected; put Administrators in: refused, nothing changed.
3. `tools/both.py` (root, test machine with a user `mary`): logon hours (cmd part) and logon rights at once, on and off in any order; passed on 29 December.
4. A startup script that sleeps for an hour: the logon screen comes after the time limit.
5. `tools/ev.py` (root): process tracking on and off, events 592 and 612. Then `qa/smoke/every.py`, `arguments.py`, `buttons.py`.
