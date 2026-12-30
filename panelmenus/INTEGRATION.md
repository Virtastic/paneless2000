# panelmenus/: right-click menus of the Start button and of Quick Launch (round 5: B7, B8)

No panel rebuild. A GTK3 module, `libpaneless-panelmenus.so`, is loaded by xfce4-panel only. It answers a right click (or
Ctrl + click) on launcher and Show Desktop buttons before the panel does. The empty taskbar, clock, tray icons and
taskbar buttons keep their menus. `PANELESS_NO_PANELMENUS=1` turns it off. Works with xfce4-panel +paneless3 to +paneless5. It also watches `drag-begin` of the Quick Launch buttons: when the
dragged shortcut has left the panel's folder, the empty button is removed.

## Merge (from the project root)
    patch -p1 < panelmenus/patches/01-start-menu-folders.patch   # explorer/ (4 files), shell2/taskbar.py, startmenu/, paneless-fixes.css
    patch -p1 < panelmenus/patches/02-build.patch                # build.sh, chroot-setup.sh
Patch 02 stages `panelmenus/rootfs`, copies it after animations/, rebuilds the .so (a prebuilt one is shipped), and, after
stock-apps.list is written and before updatesafe, runs `allusers` and enables `paneless-allusers.path`.
Build log must show `allusers: N shortcuts in N folders` (36 in 7 on trial6) and no `!! panelmenus`.

## Start button
| Entry | Does |
|---|---|
| Open / Explore | `paneless-explorer ~/Start Menu` / the same with `/e,` (Folders tree) |
| Search... | `paneless-search ~/Start Menu` (Look in: Start Menu) |
| Open / Explore All Users | the same on `/usr/share/paneless/All Users/Start Menu`, shown as `C:\Documents and Settings\All Users\Start Menu` |

What the Start menu read before: only .desktop files known to GIO, plus `~/.config/autostart` (Startup). `~/Start Menu` existed
(branding-user-setup) but nothing read it, so patch 01 makes both folders real:
- `~/Start Menu`: shortcuts and folders in `Programs` appear under Programs, those beside it at the top of the menu. Programs
  installed for this user only (`~/.local/share/applications`) get a link there once; delete or move the link and the
  menu follows (`~/.config/paneless/startmenu-links.json`).
- All Users: `allusers` writes one shortcut per item of the Start menu's own tree (`X-StartMenu-Auto=true`). A systemd path unit
  repeats it after programs are installed or removed. Files an administrator adds are kept and shown to everybody.
  Deleting one of the written shortcuts does not take the program out of the menu; it comes back at the next run.
- Taskbar Properties > Advanced > Advanced... opens `~/Start Menu` (was `~/.local/share/applications`).

## Quick Launch
Works on the launcher file in `~/.config/xfce4/panel/launcher-N/`.
- Open, Send To (Desktop, Mail Recipient, My Documents), Cut, Copy, Delete, Rename, Properties work.
- Delete: Explorer's "Confirm File Delete", then the Recycle Bin. When the file has gone (Delete, or Cut + Paste) the button goes too.
- Create Shortcut is greyed: the panel has one file per button, a second file would not become a button.
- Show Desktop is not a file here: only Open works, the rest is greyed.
- Patch 01 also makes Explorer's delete question and the Recycle Bin call a shortcut by its name. They showed the file name
  (`paneless-ql-iexplore.desktop`). Two CSS rules keep the last icon whole when one or no shortcut is left.

## Known limits
- Restore from the Recycle Bin puts the file back but not the button.
- Rename uses a small "Rename / New name:" box made from memory.
- `allusers` leaves out Startup (nothing would start from it).

## References
No real screenshot of either menu was found (two web searches, plus the figures of the Sams book used by deskmenu/). `compare-*.png`
puts ours next to the labels in the CD's explorer.exe and shell32.dll and a real desktop context menu. `O&pen All Users` and
`E&xplore All Users` are read from explorer.exe; the order and the bold Open are from the task and a forum post.
