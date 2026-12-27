# Round 21, consoles2: Configure Computer Now, Import/Export Policy, Font window

Whole files under `rootfs/<part>/rootfs/`; patches (`patch -p1`) dry-run clean against the tree of 2026-12-27 17:10 (with `logon` and `files`). The patches lack one link: copy `admintools/…/multi-user.target.wants/ment2k-security-set.service` from `rootfs/`.

- **admintools** helper: words `security-set` (JSON on standard input: fixed names, checked values, no path, no command) and `security-finish`. Same polkit action, password every time. `privileged.run(..., text=)` hands over the set.
- **admintools** `ment2k-security-set.service` (new, line in `services.tsv`): runs only if `/etc/ment2k/security-set.pending` exists, after `ment2k-account-policy.service`, before logon screen and smbd.
- **admintools** `snap_sectmpl.py` (Configure, Import, Export), `snap_secpol.py` (`change_all()`, Security Settings menu), dlg/wsecedit 212 · **shellnet** share helper: `security` takes `"later": true` (writes smb.conf, touches no service) · **accessories2** `fontdlg.py`: letters of Font, Font style, Size.
- Everything or nothing: the old texts of the files are noted first; a refusal puts them back, a power cut is completed at the next start. The account policies come last, through `acctpolicy.change()` with its own way back.
- **Fault in the merged tree, repaired here:** `snap_secpol.py` and `snap_users.py` (toolsreal) left `/usr/local/lib/ment2k/security` on `sys.path`; its `w2k.py` hid the accessories' package `w2k`, so Import Template, and Font and Export in the registry editors opened in the same process, ended with ImportError. `cpl2/users.py` does the same in a process of its own: not changed.
- `chmod 0755` for both helpers as before. No new package, no new polkit action.

## Test after merging
1. `python3 -I tests/set-test.py HELPER` on any computer (cut and refusal at each of 14 steps, 12 invalid sets): `bad: 0`.
2. mmc, Security Configuration and Analysis: Open database, `hisecws`, Configure Computer Now, once cancel the password, once give it; Analyze; restart; log on. `tests/cut.py` holds the helper in the middle for a cut of power.
3. Back to the defaults: Local Security Policy > Security Settings > Import Policy > `setup security`.
4. Notepad > Format > Font: Alt+S, 36, Alt+F, Alt+Y.

## Owner's guide
Way back from any security setting: step 3, or as a last way in F8 > Safe Mode with Command Prompt and `acctpolicy.py off` (see `qa/round22/logon`).
