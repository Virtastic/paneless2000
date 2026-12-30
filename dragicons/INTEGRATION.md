# dragicons: icons and files are dragged as in Windows 2000

User, 2026-12-23: "icons when dragging do not drag like they do in windows 2000". References: `refs/` (Microsoft's own drag pictures),
drag pointers from the CD's ole32.dll, shortcut arrow = icon 30 of the CD's shell32.dll. The DLLs themselves are not kept here.

| Part | What it does |
|---|---|
| `rootfs/usr/local/lib/paneless/dragicons/` | GTK3 module for every program (`Xsession.d/69paneless-dragicons`): half see-through picture that follows the pointer, and the four pointers (crossed circle, dotted box, plus, shortcut arrow). `PANELESS_NO_DRAG=1` = off |
| `rootfs/usr/share/icons/Chicago95_Standard_Cursors/cursors/` | the pointers in all sizes (`tools/make-drag-cursors.py`); copy after `fonts/`, whose `xcursor-add-2x.py` must not touch them |
| `rootfs/usr/share/paneless/overlays/` | the shortcut arrow (`tools/shortcut-arrow.py`), drawn by xfdesktop and Explorer |
| `xfdesktop/` | Ubuntu's xfdesktop4 with patch 3001, version `4.20.1-1ubuntu2+paneless2`; build with `build-xfdesktop.sh`. The patch is written by `edit.py` |

What patch 3001 changes: an icon stays exactly where it is dropped (the distance from its grid slot is in
`~/.config/xfce4/desktop/free-positions`); several icons keep their distance to each other; Ctrl copies, Ctrl+Shift makes a shortcut, the
right button asks; Recycle Bin, My Documents and shortcuts to folders take drops, My Computer and My Network Places do not; no menu on
Shift+click, no window list on the middle button, an icon's menu comes when the right button is released.

Rules found the hard way
- The icon view's own `drag-data-received` handler answers "no" after ours: the emission is stopped, else a quick drop does nothing.
- A position belongs to the NEW file's name ("Copy of X"), never to the old one, or the original jumps.
- Refresh must be the program's own `reload` action (deskmenu): reloading only the model lets every icon take the first free slot.
- GDK says nothing while the answer stays "no" from the start: the module sets the crossed circle itself after 60 ms.
- Explorer answers xfdesktop's D-Bus call first and works afterwards (`answered` in `explorer.py`), or "Timeout was reached" appears
  while the user still reads "Confirm File Delete".
- Quick Launch is patch 2009 of xfce4-panel (`animations/xfce4-panel`); its flat buttons are in `theme-fixes` `paneless-fixes.css`.

Tested 2026-12-23 in the 2x test machine (desktop, Explorer in all five views, Quick Launch). Not planned: free positions inside Explorer windows.
