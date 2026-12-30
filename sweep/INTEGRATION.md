# sweep/: merge steps

1. `rootfs/` is staged by build.sh and copied in chroot-setup.sh after toolsreal/ (done by the main session). It must stay after explorer/, cpl2/
   and toolsreal/ (Format imports `/usr/local/lib/paneless/admintools/diskops.py`).
2. From the project root, in this order, each clean on the tree of 2026-12-22 13:00:
   `for p in sweep/patches/0*.patch; do patch -p1 --no-backup-if-mismatch < $p; done`
   Patches and rootfs belong together: 01, 02 and 05 call modules that are only in `rootfs/`.
3. Refresh the Win2K icon cache after the copy (new icons `paneless-network-drive`, `-off`, `paneless-add-network-place`, `paneless-entire-network`).
4. Keep the executable bits of `paneless-cpl2`, `deskmenu-helper`, `paneless-startmenu`, `paneless-office` and `build.sh`.
5. 07 changes the kernel line in build.sh (own decision of the main session): live session in en_US.UTF-8, about 1.3 s more at boot in the VM.
6. No new packages, no new sudo or polkit rule. `gigolo` is no longer called.

| Patch | Files |
|---|---|
| 01 | explorer/: explorer, fileops, model, props, shellns, views |
| 02 | cpl2/: paneless-cpl2, w2kdlg.py |
| 03 | shell2/: search.py, folderoptions.py |
| 04 | deskmenu/: deskmenu-helper |
| 05 | startmenu/: paneless-startmenu |
| 06 | office/: paneless-office |
| 07 | build.sh |

New programs with a shortcut: add them to `shell3/.../programs.txt`, else Properties > Shortcut shows "<shortcut name>.exe", read-only.

## Tested in the VM (session of trial3 with these files copied in)
- Shortcut names: `tools/test-shortcut-names.py` (run it in the guest) over 353 shortcuts: none shows the internal name, every translated command
  comes back the same; 28 have no Windows name and are read-only. By hand: OK without a change leaves the file byte for byte the same; `nosuch.exe`
  gives the message and the box stays open; `notepad.exe readme.txt` is saved as the real command and the shortcut stays trusted.
- Map, open, disconnect a drive; wrong and right password; Connect As; Add Network Place; Favorites; Format of a USB stick (quick); Recycle Bin
  settings; Copying box with 6000 files.

## Not tested
- A built ISO with these patches; 2x; the kernel parameter of 07 (read from casper's script, not booted).
- A real Windows or Samba server (only WebDAV servers on this machine); full (not quick) format; a mapped drive whose server is off at logon.
- The desktop's My Computer > Map Network Drive entry and Start > Synchronize by mouse.
