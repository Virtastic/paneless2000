# consoles, round 10: how to merge

`patches/` from the project root, in the order of their numbers, each `patch -p1`. Checked on copies: they give exactly my tested files, and they
also apply after all patches that look, system, programs and shell had on 2026-12-24 at 08:00 (order: look, system, programs, shell, consoles).
In that order four files of shell's patches 01, 03 and 05 (explorer.py, views.py, search.py, winnet) have hunks that do not apply after look and system; that is
between those areas, not from here.

| Patch | Folders | What |
|---|---|---|
| 01-consoles | admintools (also procnames.py, groups.tsv), shell3 (console.py, programs.txt), startmenu, cmd (wintools), explorer (shellns), branding (drive-letter), linuxapps | MMC base, System Information, Device Manager, Disk Management; `paneless-startmenu` also holds the policies of the Start menu |
| 02-helpers | admintools, toolsreal (the two root helpers) | see the table below, please review |
| 03-backup | systools | types, options, System State, reports, files counted without folders; `w2kui.py` there becomes nearly the same as in admintools |
| 04-tasks | shellfolders | several schedules, idle, repeat, limits, log, pause; policies for tasks |
| 05-users-system | toolsreal, apps (paneless-cpl), shell3 (sysdlg.py), grub (42_paneless_f8) | rename, profile page, profile delete, Startup and Recovery; the boot menu keeps the seconds that were set there |
| 06-policies | security, shell2, cpl2, cmd (cmdlang) | programs obey gpedit.msc; Task Manager: menus by keyboard, letters, comes back from the tray with its frame |

All six belong together: the windows call the helpers of 02, and 01/06 need `policy.py` from the new files.

New files (bash, project root):

```sh
R=qa/round10/consoles/rootfs; D=usr/share/paneless/cpl2/dlg; L=usr/local/lib/paneless
mkdir -p {admintools,systools,shellfolders}/rootfs/$D admintools/rootfs/{usr/local/bin,usr/share/applications,usr/share/mime/packages} apps2/rootfs/usr/share/icons/Win2K
cp -r $R/$D/{mmcndmgr,mmc,msinfo32,usbui,devmgr,dmdskmgr,localsec,gptext} admintools/rootfs/$D/
cp -r $R/$D/ntbackup systools/rootfs/$D/;  cp -r $R/$D/mstask shellfolders/rootfs/$D/
cp $R/usr/lib/paneless-systools/ntbackup_options.py systools/rootfs/usr/lib/paneless-systools/
cp $R/$L/policy.py admintools/rootfs/$L/;  cp $R/$L/admintools/*.py admintools/rootfs/$L/admintools/
cp -r $R/usr/local/share/paneless/admintools/. admintools/rootfs/usr/local/share/paneless/admintools/
cp $R/usr/local/bin/paneless-mmc admintools/rootfs/usr/local/bin/;  cp $R/usr/share/paneless/policies.json admintools/rootfs/usr/share/paneless/
cp $R/usr/share/applications/*.desktop admintools/rootfs/usr/share/applications/;  cp $R/usr/share/mime/packages/paneless-mmc.xml admintools/rootfs/usr/share/mime/packages/
cp -r $R/usr/share/icons/Win2K/. apps2/rootfs/usr/share/icons/Win2K/
chmod 755 admintools/rootfs/$L/policy.py admintools/rootfs/usr/local/bin/paneless-mmc
```

- Build (`chroot-setup.sh`) and update of installed machines: `update-mime-database /usr/share/mime` and `update-desktop-database /usr/share/applications`
  after the overlays (the first one is not called anywhere yet), then the icon cache of Win2K. Without it .msc and .nfo files open in Notepad.
- No new packages, no sudoers entry, no polkit rule, no group. No unit files in the image.
- `startmenu/`, `security/`, `shell2/`, `cpl2/`, `cmd/` work without `policy.py`, too: then nothing is restricted.
- Files that must stay the same twice: none in oexpress/, oedialogs/, oesweep/. `w2kui.py` is in admintools and systools: change both (patch 04 of system does;
  look's patch 11 changes the measures in admintools only; admintools has no `set_no_show_all` line from here because look brings the same one).
- `tools/`: `make_symbols.py`, `make_pictures.py` (pictures of the taskpads), `make_policies.py SYSTEM.ADM OUT` (policies.json) from the extracted CD files.
- A file that is made at run time and that an update must not touch: `/etc/paneless/{policies.json,drive-letters.conf}`, `/etc/default/grub.d/95-paneless-startup.cfg`,
  `/etc/sysctl.d/90-paneless-startup.conf`, `/etc/udev/rules.d/90-paneless-device-wake.rules`.

## New helper verbs (all through pkexec with the actions that are there; the password is asked as before)

| Helper, verb | Does | Checks |
|---|---|---|
| admintools `device-wake <sysfs path> on|off` | `power/wakeup` of one device and a udev rule for it | path by pattern and inside /sys/devices; only bus usb, pci, serio; the switch must exist; at most 100 rules |
| admintools `drive-letter <device> <letter>` | one line in drive-letters.conf, udev event; nothing is mounted or written on the disk | D to Z; device by pattern and existing; never the volume with C:; a used letter is refused; volume number by pattern |
| admintools `policy <Name> none|0|1|2` | one value in policies.json | name and value only from /usr/share/paneless/policies.json (18 names); the file is rebuilt from known names only |
| admintools `startup-options <seconds> true|false` | GRUB_TIMEOUT in 95-paneless-startup.cfg, `update-grub`; kernel.panic 10 or 0 | number 0 to 500, exact words; only with /boot/grub/grub.cfg; fixed environment; old file back if update-grub fails |
| lusrmgr `user-rename {name,new}` | usermod -l, groupmod, subuid/subgid, AccountsService; the network-sharing password is dropped | name by pattern, free, uid 1000 to 59999, not oneself, not logged on, not the automatic logon |
| lusrmgr `user-home {name,home}` | usermod -d -m | only /home/NAME by pattern, must not exist; same limits for the user; old folder a real one below /home |
| lusrmgr `profile-delete {name}` | erases the home folder, then a fresh one from /etc/skel | same limits for the user; folder owned by the user, no link, same file system as /home, nothing mounted or shared in it; links are never followed |

`policy`: it restricts only what a program shows or starts, as the CD's Explain texts say. It is no security border, and none of the 18 can switch off
the lock, updates, passwords or a warning.

After the merge, look at: Start > Run `mmc`, `gpedit.msc`; a double click on a .msc and a .nfo file; System > Advanced > Startup and Recovery on an installed
machine; Backup > Tools > Options; a scheduled task with two schedules.
