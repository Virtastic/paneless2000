# Round 8, explorer: how to merge

Made against the project's files of 2026-12-23 20:05 (still identical then). All paths are from the project root.

1. **First** the current `dragicons/rootfs` and its xfdesktop package: everything was tested on top of them.
2. `patch -p1 < qa/round8/explorer/patches/01-explorer-list-and-dropping.patch`, then `02-explorer-commands.patch`. They belong together: one alone
   does not start. The topics (drag, undo, Properties, Send To) meet in the same functions, so they are split by layer, not by topic.
3. `03-desktop-menu.patch`. It needs step 2: the menu asks Explorer over D-Bus (`org.paneless.Shell`), but still opens without it.
4. `04-open-save.patch`. It needs step 2.
5. Files that a patch cannot carry, from `qa/round8/explorer/rootfs/`:
   - `usr/share/paneless/explorer/newlink.png` to `explorer/rootfs/` (bitmap 5001 of appwiz.cpl)
   - `usr/local/lib/paneless/deskmenu/libpaneless-deskmenu.so` to `deskmenu/rootfs/`. **Rebuild it** if the C file changes again; inside `animations/tools/broot`:
     `gcc -shared -fPIC -O2 -Wall $(pkg-config --cflags gtk+-3.0) -o OUT.so paneless-deskmenu-module.c $(pkg-config --libs gtk+-3.0) -ldl`

The whole new files are also in `qa/round8/explorer/rootfs/`; the patches give exactly these.

## New files
Explorer: `dropping.py` (receiving side of drag and drop), `columns.py`, `docprops.py`, `shortcuts.py`, `launching.py` (Run, key, Change Icon), `sendto.py`, `newlink.py`.
Open/Save: `files.py`. No new programs, so nothing for `programs.txt`. No new packages (Wnck is in the image).

## What touches the main session's current work
- `views.py`: `_drag_motion`, `_drag_leave`, `_drag_drop`, `_drag_received` moved to `dropping.py`, which the tree also uses. The pointer still says Move over its own
  folder. In `_paint_item` only the Name column's place changed; the list's `_drag_begin` is untouched, the tree has its own new one.
- `explorer.py`: `main()` is unchanged. `do_dbus_register` is new: the interface must exist before the name is taken, or the call that starts Explorer fails.
- `filedlg/.../w2k.py`: **`Gtk.grab_add`/`grab_remove` do not exist in this PyGObject**; use the widget's methods. A list must emit `chosen` before `destroy()`.

## Things to know
- `~/SendTo` is made the first time the menu opens; it needs nothing in `/etc/skel`.
- Shortcut keys are in xfconf `xfce4-keyboard-shortcuts`, `/commands/custom/...`, as `paneless-explorer --shortcut PATH`.
- Run minimized/maximized is `Exec=paneless-explorer --start=min|max -- COMMAND`; code that reads `Exec=` of a user's shortcut should use `launching.split_run`.
- Read-only on a folder is the extended attribute `user.DOSATTRIB`; the folder's own rights are not changed.
- The Start menu's Send To (taskbar area) can use the same list: `org.paneless.Explorer` `/org/paneless/Shell` `DesktopMenu` and `SendTo`.

## For the xfdesktop patch
Accept a drive dragged out of My Computer (Explorer offers `text/uri-list` with the drive's top folder) and make a shortcut of it.

## Check after merging
Drag into the tree and Ctrl+Z; right click in an Open window; choose another folder in "Look in"; Send To on the desktop with no Explorer window open.
