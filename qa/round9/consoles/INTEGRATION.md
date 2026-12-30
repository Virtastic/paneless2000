# consoles: how to merge

`patches/` apply from the project root in this order, each `patch -p1`. They give exactly the files in `rootfs/` (checked on a copy). They also
apply after all patches of cmdline, programs, controlpanel and shellnet (checked in that order; `programs.txt` with an offset). Do not copy
`rootfs/usr/share/paneless/startmenu/programs.txt` as a whole file: cmdline and programs change it too.

| Patch | Folders it changes | New files |
|---|---|---|
| 01-console-base | admintools (mmc, w2kui, helper) | admintools: `tpl.py` |
| 02-new-programs | admintools (main), shell3 (console.py, programs.txt), popups (crash-note, crashwatch), apps (Administrative Tools) | admintools: `snap_secpol.py`, `snap_certs.py`, `dxdiag.py`, `sigverif.py`, `drwtsn32.py`; popups: `crashlog.py`; apps: `secpol.desktop` |
| 03-event-viewer-services | admintools (snap_events, snap_services) | admintools: `evtfile.py` |
| 04-registry-sysinfo | admintools (regedit, snap_sysinfo) | |
| 05-task-manager | security (taskmgr.py) | |
| 06-backup | systools (ntbackup.py) | |
| 07-scheduled-tasks | shellfolders (taskui.py) | |

01 must come first: 02 to 05 use `tpl.py`. 02 to 07 do not depend on each other, but 03 and 04 are tested only together with 02.

After the patches (bash, project root; a patch carries neither modes nor pictures):

```sh
R=qa/round9/consoles/rootfs
chmod 755 admintools/rootfs/usr/local/lib/paneless/admintools/main.py       # programs.txt starts it by its name: without this dxdiag, sigverif, drwtsn32 do not open
chmod 755 "apps/rootfs/usr/share/paneless/Administrative Tools/secpol.desktop"
mkdir -p admintools/rootfs/usr/share/paneless/cpl2/dlg admintools/rootfs/usr/share/icons/Win2K
cp -r $R/usr/share/paneless/cpl2/dlg/. admintools/rootfs/usr/share/paneless/cpl2/dlg/                          # dialog layouts
cp -r $R/usr/local/share/paneless/admintools/icons/. admintools/rootfs/usr/local/share/paneless/admintools/icons/
cp -r $R/usr/share/icons/Win2K/. admintools/rootfs/usr/share/icons/Win2K/                                  # icon paneless-admin-secpol
```

- `gtk-update-icon-cache` for Win2K has to run after this overlay, in the image and in the update of installed machines.
- `paneless-admintools-helper` stays 755, root. It has five new actions: journal-limit, service-recovery, service-pause, service-resume, logon-setting
  and their checks. They run through the polkit action that is there already and asks for the password. No new polkit rule, no sudoers entry.
- The layouts need `w2kdlg.py` of cpl2 in the image (it is there).
- New packages: none.
- New unit files in the image: none. Drop-ins (`/etc/systemd/system/NAME.service.d/`, journald) appear only when the user sets something.
- systools has its own copies of `w2kui.py` and `mmc.py`; they are not changed and not needed.
- Files that must stay the same twice: none of these are in oexpress/, oedialogs/ or oesweep/.
- Icons can be made again: `tools/build_icons.py` (reads the extracted CD files).

After the merge, look at: Start > Run `secpol.msc`, `dxdiag`, `sigverif`, `drwtsn32`; Administrative Tools (5 items, all with icons); on an
**installed** machine the password question of Services > Pause and of Local Security Policy (never seen in this round, see REPORT.md).
