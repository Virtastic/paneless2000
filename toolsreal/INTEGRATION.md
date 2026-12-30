# toolsreal: merge notes

What it is: the admin tools, Task Manager, Backup, Disk Cleanup and Defragmenter do real work. What was tested, control by control: `REALITY.md`.

## Merge
1. Apply `patches/*.patch` in number order with `patch -p1` from the project folder. Each one also applies alone. If one no longer fits, run
   `python3 toolsreal/tools/mkpatches.py`, then `toolsreal/tools/checkseq.sh`.
2. `build.sh`, next to the admintools line: `mkdir -p "$STAGE/toolsreal" && cp -a "$HERE/toolsreal/rootfs" "$STAGE/toolsreal/"`
3. `chroot-setup.sh`, after the `shell3/` block and before `perf/` (nothing later overwrites these files):
   ```
   cp -a "$S/toolsreal/rootfs/." /
   chmod 755 /usr/local/bin/perfmon /usr/local/libexec/paneless-lusrmgr-helper
   chown root:root /usr/local/bin/perfmon /usr/local/libexec/paneless-lusrmgr-helper /usr/share/polkit-1/actions/org.paneless.lusrmgr.policy
   ```
4. No new packages. Start > Run and cmd need no new line: `perfmon` and `perfmon.msc` are already in `programs.txt`.

Patches 01, 02, 04, 07, 09 and 14 need the files in `rootfs/`: do not merge them without it.

## Patches
| Patch | What changes for the user |
|---|---|
| 01 | Performance opens System Monitor, not Task Manager |
| 02 | Local Users and Groups, Shared Folders: New, Delete, Set Password, Properties work |
| 03 | property sheets have no Minimize button |
| 04 | Disk Management: create, delete, format, mark active, label, Check Now |
| 05 | Task Manager: icon views, raising priority, one End Program box and in front |
| 06 | Backup opens on the page that was asked for |
| 07 | Services: Stop also stops what would start it again, and asks about dependent services; critical ones are greyed |
| 08 | Event Viewer no longer clears when the save is cancelled; Device Manager: Update Driver works, speaker amplifier cannot be disabled |
| 09 | consoles no longer hang after a menu is closed with Esc; Delete and arrow keys; first level open |
| 10 | Disk Cleanup counts the Recycle Bin in the live session |
| 11 | Defragmenter: no invented bar, USB volumes are listed |
| 12 | snap packages and the EFI partition take no drive letters; Disk Management shows the same letters as My Computer |
| 13 | Folder Options: four switches that did nothing are greyed |
| 14 | Registry Editor: Enter presses OK and Find Next; arrow keys in the tree |
| 15 | System Information shows real I/O and memory addresses, not zeros |
| 16 | Task Manager > New Task knows the same program names as Start > Run |

## Safety
- Root work goes through polkit with the password prompt (`auth_admin`, nothing remembered): new action `org.paneless.lusrmgr`, the existing admin
  tools helper, UDisks and systemd. There is no new rule without a prompt. Passwords go through a pipe, never on a command line.
- Disk Management refuses the system disk, the live medium, swap, CDs and write-protected disks, and a disk whose size changed since it was shown.
  Every destructive box has the safe button as default.
- The live session does not ask for a password, so **the prompt itself was not seen in these tests**. Check it once on an installed system.

## Check after the next build
1. Installed system: every command for the system disk in Disk Management must be grey. Then New User, and Format on a spare USB stick, must ask for
   the password. Close the prompt: nothing may change.
2. Pixelbook: Device Manager must refuse to disable the `max98927` amplifier.
3. Services > CUPS > Stop, then `systemctl is-active cups.socket cups.path`: both inactive.
