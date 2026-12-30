# F8: an administrator logs on before every console with all rights

Files (all under `rootfs/grub/rootfs/`, new unless noted):
- `usr/local/lib/paneless/safemode-logon` (mode 755): asks for user name and password, checks them with `unix_chkpwd` (pam_unix's own program), looks for the name in group `sudo` of `/etc/group`, then starts the console that was there before
- `etc/systemd/system/{rescue,emergency,friendly-recovery}.service.d/50-paneless-logon.conf`: puts it in front of the three root consoles
- `etc/grub.d/42_paneless_f8` (changed): without `systemd.setenv=SYSTEMD_SULOGIN_FORCE=1`. An old grub.cfg that still has the word is covered by the drop-ins too

## Merge
1. `python3 -I qa/tools/merge-part.py qa/round23/safemode`, then with `--write`. chroot-setup.sh copies `grub/rootfs/.` already; check that `safemode-logon` is 755 in the image
2. Update file: /etc/systemd and /etc/grub.d changes make engine.py run `daemon-reload` and `bootmenu()` already. The program and the drop-ins must arrive and leave together
3. `python3 -I` guide text: see the report
4. After the build: ISO menu, F8, Safe Mode with Command Prompt must open its root console without a question, as today

## Tested (VM, release 20 + overlay of 2026-12-27, every start through the real menu; `tests/f8.py`)
See the pictures. Safe Mode and Safe Mode with Command Prompt at 1x and 2x; broken fstab line in a normal start (emergency mode) and in Safe Mode; no /etc/pam.d at all; disk read-only (sysrq u); German keyboard; lockout and password rules on; expired password; blank password; power cuts between the starts; reinstalled friendly-recovery, systemd, util-linux, libpam-modules-bin, grub-common; paneless-reapply; update-grub.

## Open
- Disk not found or not mountable: dracut's own shell in the start files opens without a password (as before this change). Not reachable from the F8 menu by itself. `rd.shell=0` would close it, but then a disk that needs a manual fsck can only be repaired from the stick: a decision, not made here
- Safe Mode with Networking still has Linux's `login`: name and password, but any user of the computer, and the account lockout applies there
- Not tested: the real ISO, a real update file and its removal, an fscrypt profile, the Pixelbook itself, a domain administrator (only local accounts can log on here)
