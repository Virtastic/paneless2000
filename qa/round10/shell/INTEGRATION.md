# Round 10, shell: how to merge

Made against release 5 (final16). The patches apply one after the other with `patch -p1` from the project folder, in the order of their
numbers. At the time of writing no other round-10 area changes one of these files.

| Patch | Module | What |
|---|---|---|
| 01-explorer | explorer | free icon positions, Run as..., Open With submenu, Favorites and Search bars, Search Results as a folder, AutoPlay, Recycle Bin settings, Start > Documents, settings kept at log off |
| 02-cpl2 | cpl2 | `runas` and `recyclebin` windows, five CD dialog templates, w2kdlg additions |
| 03-shell2 | shell2 | File Types page, Open With list, Search as a pane, `.fnd` files, Taskbar Properties > Add... and Remove... |
| 04-deskmenu | deskmenu | desktop menu: Run as..., Open With submenu; Recycle Bin Properties calls the new window |
| 05-cmd | cmd | `net use`, `ping`: names of computers on the local network, login questions, `copy`/`xcopy` to a network drive |
| 06-keys | keys | Enter = OK, Esc and letters in menus |
| 07-startmenu | startmenu | `--tree` and the action `remove`, for Taskbar and Start Menu Properties |

**Belong together: all except 05-cmd and 06-keys**, which also work alone: explorer needs `search.py`, `filetypes.py` (shell2) and `runas.py`, `recycle.py` (cpl2); `paneless-search` is now a
two-line script that starts Explorer; deskmenu calls `paneless-cpl2 recyclebin` and `paneless-cpl2 runas`;
`taskbar.py` (shell2) needs `newlink.py` (explorer) and the new `paneless-startmenu`.

## Files
- New, module `explorer`: `places.py`, `openlist.py`, `favbar.py`, `searchbar.py`, `discs.py`
- New, module `cpl2`: `runas.py`, `recycle.py`, `dlg/shell32/DIALOG_1045, 1046, 1100, 1101, 1111.txt`
- New, module `shell2`: `filetypes.py`, `smtree.py`, `usr/share/mime/packages/paneless-search.xml` (chroot-setup runs update-mime-database already)
- Binary, not in the patches: `libpaneless-deskmenu.so`, `libpaneless-keys.so`. Copy them from `rootfs/` here, or build them again in `animations/tools/broot`.
- `paneless-search`, `paneless-startmenu`, `wincmd` and `winnet` keep their executable bit.

## Packages
None. Used and already in the image: `su`, `xauth`, `dbus-run-session`. `runas.py` also reads `dlg/shell32/DIALOG_1007.txt`, which module `pkginstall` brings.

## After merging, look at
- `~/.config/paneless-explorer/views.json` gets the key `pos` (icon positions); old files are read as they are.
- `~/.config/paneless/openwith.list` is new; it is made at the first Open With.
- The keys module now also loads into the desktop program, for menus only.
