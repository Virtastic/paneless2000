# cmdline: how to merge

No new packages, no sudoers, no polkit, nothing compiled. Administrator changes use pkexec and the helpers that exist already.

## Patches (from the project root, in this order: `patch -p1 < qa/round9/cmdline/patches/NAME`)

| Patch | Layer | What |
| --- | --- | --- |
| 01-command-interpreter | cmd | new `cmdlang`; `cmd`, `cmd-shell`, `wincmd` use it |
| 02-console-programs | cmd, admintools, toolsreal | new `wintools`; `winnet`, `usage.txt`, `procnames.py`, `diskops.py` |
| 03-console-window | cmd | `paneless-console`: full screen, copy, Properties keys |
| 04-batch-files | wine | `.bat` and `.cmd` by double click go to cmdlang |
| 05-run-dialog | startmenu, shell3 | arguments, `\`, console programs; `programs.txt` |
| 06-chroot-setup | chroot-setup.sh | chmod 755 for `cmdlang` and `wintools` |

Dry run against the tree of 2026-12-24: all six clean. `rootfs/` holds the same files whole.

- **Without 06 cmd does not start** (`patch` creates `cmdlang` without the executable bit; a copy from `rootfs/` keeps it). `chroot-setup.sh` is the image's build script: read it before use.
- 01 and 02 belong together. 02 changes `diskops.py`: Disk Management's Format and Create Partition also get real FAT32 now;
  `guard()` is untouched. Only format was tested, not Disk Management's windows.
- 04 and 05 change files that area **programs** changes too (`paneless-wine`, `paneless-startmenu`, `programs.txt`; **consoles** also
  `programs.txt`). Merge by patch, never by copying the file. 04 and 05 were really applied on top of the copies of programs:
  clean with offsets, syntax checked.
- An installed computer needs the same files through the update path; new files: `cmdlang`, `wintools` (755).
- Way back: `PANELESS_CMD_BASH=1` starts the earlier bash version (`cmdrc` stays in the image).

## Needs from others

- net user, net localgroup: `/usr/local/libexec/paneless-lusrmgr-helper` (there).
- net share, session, file, config server: `/usr/local/libexec/paneless-share-helper`, `/etc/samba/shares.json`, smbd (area shellnet).
  Without them they say "The Server service is not started".
- Group names: `/usr/share/paneless/groups.tsv`; without it cacls knows only users.

## To test after merging

1. Installed computer, own account: `net user NAME * /add`, `runas /user:administrator cmd`, `route add`, each with the password box,
   once cancelled and once with a wrong password.
2. The four `net` commands of shellnet, then `net use Z: \\server\share`, `Z:`, `dir`.
3. Disk Management: Format as FAT32 on a USB stick (not the system disk).
4. Run: `certmgr.msc secpol.msc dxdiag drwtsn32 sigverif wab clipbrd wscript`.
