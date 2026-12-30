# Encrypting File System and disk quotas

Off in a fresh system: no PAM line, no running service, no file system feature, no mount option until the owner uses them.

## Merge
1. `qa/tools/merge-part.py qa/round22/files` (three ways; base = project of 2026-12-27 16:30, `regedt32` and `logon` included). `patches/` holds the same, pictures and `.mo` in `BINARIES.txt`.
2. `PKG22`: `fscrypt libpam-fscrypt quota`. Directly afterwards `pam-auth-update --disable fscrypt` (its profile switches itself on) and `systemctl disable quota.service quotarpc.service`.
   `libc.mo` is reported as BINARY: made by `syserr/build.py`. Check in the image: `grep -r fscrypt /etc/pam.d` prints nothing. Left on by mistake it does no harm: every line is "optional". The update file has to do the same after dpkg.
3. `syserr` before `updatesafe`, as always. `services.tsv` has 4 new lines. Two new polkit actions, `org.paneless.efs.helper` and `org.paneless.quota.helper`: password every time.

## Encryption
| Where | What |
|---|---|
| `explorer` `usr/lib/paneless/efs.py` | all of it for the user: convert, copy, take up what a power cut left (`tidy()`). Existing files are copied, compared, then exchanged in one step |
| `explorer` `paneless-efs-helper`, unit `paneless-efs` | root part: keys, agents, automatic logon; `left`, `off` for the removal of an update |
| `explorer` `efsui.py`, `fileprops.py`, `fileops.py` | Advanced Attributes, Encryption Warning, Confirm, copying |
| `admintools` `efssetup.py`, `/usr/local/bin/paneless-efs`, `snap_secpol.py` | first certificate, unlock window, recovery agents |
| `cmd` `wintools`; `systools` `ntbackup_efs.py`; `toolsreal`, `cpl2`, `winnet` | CIPHER; Backup; warning before an administrator sets a password |

- Why fscrypt: gocryptfs mounts every folder (it cannot be moved, renamed or deleted, no single files). fscrypt is in the kernel, GRUB still starts the disk.
- The feature `encrypt` is set with the first file, the journal is emptied before. The next unclean start after that makes one full disk check.
- Different from Windows 2000: a folder that is not empty can only be encrypted with its contents (radio button greyed). After an administrator sets a new password, the files ask for the old one or the certificate.
- Known limits: while a user is logged on, root can read his files. After `runas` as somebody else his key closes with that program. Automatic logon keeps the key on the disk (root only).

## Quota
`shellnet` `paneless-quota-helper` (also the service `paneless-quota`, on only while a drive has quotas), `explorer` `diskquota.py`, `cpl2/quota.py`, `driveprops.py`. No fstab, no boot loader; if anything is wrong, quotas are off and the machine starts.
- A user over the limit can log on: he has 64 MB of room until his session is a minute old. Logging on again and again gives it again.
- **The first logon of a new user takes about 530 MB** (Windows programs' folder): a limit below 1 GB stops him.
- Switched off: entries are deleted too (Windows keeps them). Not built: dialog 152 (files of a user), group policy page 151.

## Turning it on (owner's guide)
1. Right-click a folder > Properties > Advanced > "Encrypt contents to secure data" > OK > OK.
2. The first time Windows asks for your password and makes a recovery certificate. **Save it on a USB stick and keep its password.** Forgotten password and lost certificate = files lost for good.
3. Encrypted files open by themselves after you log on. Other users get "Access is denied.". A copy on a USB stick is not encrypted.
4. Change your password with Ctrl+Alt+Del. If an administrator sets it, the next logon asks for the old one or the certificate.
5. Old traces of the file: `cipher /w:C:\` in the Command Prompt.
6. Quotas: My Computer > right-click C: > Properties > Quota > Enable quota management. Limits per user: Quota Entries.

## Updated instead of newly installed
Same files, all off. Removing the update: `update/target/engine.py` refuses while something is encrypted (else nobody could open it) and switches PAM profile, units and quotas off.
Helpers tried in the machine (refused with encrypted files; then all decrypted, off, packages removed, restart, logon); the wizard itself was not run.

## Test after merging
1. `qa/smoke/every.py`; logon, sudo, password change. 2. Encrypt a folder with contents, restart, read it, other user refused. 3. Hard power-off during encryption: nothing missing. 4. Quota on, restart, off: no `/.aquota.user`, no `usrjquota` in `/proc/mounts`.
5. Install and remove the update with an encrypted file: refused. Scripts used here: `tests/` (run as root in a test machine; they delete things and set passwords).

## Not verified
Pixelbook (speed on eMMC/NVMe, sleep), real screenshots (none could be fetched; compared with the CD's templates), smart cards, the update wizard's refusal.
