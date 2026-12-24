# Taskbar (round 8): how to merge

Everything is in `rootfs/` as whole files; for files that exist already there is a patch (paths from the project root, all apply cleanly to the state of 2026-12-23 20:05).

## 1. Changed files: `patch -p1 < qa/round8/taskbar/patches/NN...`
| Patch | Files | Note |
|---|---|---|
| **04-menu-deadlock** | `animations/.../effects/ment2k-effects-module.c` | **take this one even if nothing else.** Also copy `libment2k-effects.so` (mode 755) or rebuild it |
| 01-startmenu | `startmenu/.../bin/ment2k-startmenu` | needs `smedit.py` (below), else the menu does not start |
| 02-window-commands | `tray/.../bin/ment2k-taskbar`, `tray/.../tray/arrange.py` | |
| 03-taskbar-properties | `shell2/.../ment2k-shell2/taskbar.py` | `enable-struts`, action `resort` |
| 05-tasklist-order | `theme-fixes/.../xfce4-panel.xml` | sort-order 4 -> 0 (no dragging of buttons). Any other copy of this file must agree |

If an accompanying copy of one of these files lives elsewhere (`rootfs/`), change both.

## 2. New files
- `usr/local/lib/ment2k/startmenu/smedit.py` -> `startmenu/rootfs/`.
- The rest into a folder of its own (say `taskbar3/rootfs`), copied **after `panelmenus/`** in chroot-setup.sh, before `perf`, cleanup and `updatesafe`; build.sh must stage it:
  `usr/local/lib/ment2k/taskbar/` (2 C files, header, .so, `toolbars.py`), `usr/lib/x86_64-linux-gnu/xfce4/panel/plugins/libment2k-toolbar.so`,
  `usr/share/xfce4/panel/plugins/ment2k-toolbar.desktop`, `etc/X11/Xsession.d/69ment2k-00taskbar`.
- **The name `69ment2k-00taskbar` matters**: the module must be in GTK3_MODULES before panelmenus (else the right click on Quick Launch's handle goes to the
  button beside it), and `libment2k-apps3.so` stays first. Seen after a normal logon: apps3 ... effects, taskbar, panelmenus.

Build (Ubuntu 26.04 root, `animations/tools/broot`), in `usr/local/lib/ment2k/taskbar`:

    gcc -shared -fPIC -O2 -Wall -Wno-unused-parameter $(pkg-config --cflags gtk+-3.0 gio-unix-2.0) -o OUT.so FILE.c $(pkg-config --libs gtk+-3.0) -lX11

`ment2k-taskbar-module.c` -> `libment2k-taskbar.so` beside it; `ment2k-toolbar.c` -> the plugin folder above. `ment2k-effects-module.c` as animations/ builds it.
`MENT2K_NO_TASKBAR=1` turns the module off.

## 3. What depends on the xfce4-panel version
Tested with +ment2k4 and +ment2k5. After a rebuild check these:
- type names `XfcePanelWindow`, `XfceTasklist`, `XfceLauncherPlugin`, `XfceShowDesktopPlugin`, `SeparatorPlugin`/`XfceSeparatorPlugin`, `XfceArrowButton`; widget name `launcher-arrow`;
- plugin numbers 5 Start, 9/14/17 Quick Launch, 3 buttons, 4 empty part, 1 notification area, 12 clock. New toolbars take 30 and up, between 4 and 1;
- the entries of the taskbar's own menu (patch 2004: `_Toolbars`, `_Address`, `_Links`, `_Desktop`, `_New Toolbar...`): the module finds them by their text;
- window property `enable-struts`, functions `xfce_panel_plugin_block_autohide` and `xfce_panel_plugin_set_small` (looked up at run time);
- patch 2009 (Quick Launch takes icons) and the folder drop do not collide: mine is only on the empty part (plugin 4). The buttons' own drag handler is disconnected by the module.
- The toolbar buttons have the same flat look as the Quick Launch block of `ment2k-fixes.css`, but bring their own CSS.

Start menu and panel talk over the session bus (`org.ment2k.StartMenu`: signal `Shown`, actions `drag-open`, `drop`, `open-text`, `resort`) and over
`$XDG_RUNTIME_DIR/ment2k-start-button` (place and edge of the Start button). Merge 01 and the module together.

## 4. Wanted inside xfce4-panel (optional, with the next rebuild; worked around until then)
1. `panel/panel-window.c`, `panel_window_focus` (about line 4358): `_NET_ACTIVE_WINDOW` is sent without a time and with `StructureNotifyMask`, so marco ignores it and a text
   field in the panel gets no keyboard. Use `SubstructureRedirectMask | SubstructureNotifyMask`, `data.l[0] = 2`, `data.l[1] = gdk_x11_get_server_time(...)`.
   The Address toolbar sets the focus itself meanwhile (`entry_event`).
2. `plugins/tasklist/tasklist-widget.c` (about line 2265): dragging over a button activates with an old time (refused) and minimizes the active window. The module replaces it.

## 5. Check after the build
1. Log on, right click Programs > any item: menu, nothing starts. 2. Drag an item up and down: the order stays after a new logon.
3. Drag the taskbar's edge up, then the taskbar to the left and back. 4. Toolbars > Desktop, then Close in its handle's menu.
5. Hold a file over a minimized window's button: the window comes up. 6. Auto hide on, Windows key: menu and taskbar visible. 7. No `MENT2K` on screen in New Toolbar and Address.

An account that exists already keeps its own `xfce4-panel.xml`, so patch 05 only reaches new users.
