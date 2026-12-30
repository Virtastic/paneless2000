# controlpanel: how to merge

`patches/` apply from the project root in this order, each `patch -p1`. They were made from `rootfs/` and give exactly those files (checked by
applying all seven to a copy). `rootfs/` holds the same files whole.

| Patch | Folders it changes | New files |
|---|---|---|
| 01-colour-schemes | cpl2, explorer, shell2, accessories, accessories2, apps2, security | cpl2: `usr/local/lib/paneless/schemes/apply`, `usr/lib/python3/dist-packages/paneless_scheme{.py,_hook.py,.pth}`, `etc/xdg/autostart/paneless-colors.desktop` |
| 02-accessibility-keys | cpl2 (access.py), tray | tray: `accesstones.py` |
| 03-battery-levels | tray | |
| 04-drop-down-lists | combos | |
| 05-several-monitors | cpl2 (display.py) | cpl2: `monitors.py`, `usr/share/paneless/cpl2/dlg/desk/DIALOG_156.txt` |
| 06-caps-lock-choice | cpl2 (intl.py) | |
| 07-mouse-pointers | cpl2 (mouse.py) | cpl2: `pointers.py`, `usr/share/paneless/cpl2/dlg/main/DIALOG_99.txt` |

After the patches:
1. `chmod 755 cpl2/rootfs/usr/local/lib/paneless/schemes/apply` (a patch does not carry the mode).
2. Copy the built module: `cp qa/round9/controlpanel/rootfs/usr/local/lib/paneless/combos/libpaneless-combos.so combos/rootfs/usr/local/lib/paneless/combos/`
   (built in `animations/tools/broot` from the C file of patch 04; a patch cannot carry it). Or build it again.
3. Installed machines get the same files by the update; the autostart entry refreshes a chosen scheme at the next log on (`VERSION` in `apply`).

Order: 02 needs 01 (High Contrast is a scheme). 05 needs 01 (same file). 03, 04, 06 and 07 stand alone.
**New packages: none.** No sudoers, polkit or group changes. Everything is written in the user's own home folder.

## Same file twice or in two areas
- `explorer/.../w2kdraw.py` is also changed by **shellnet** (hand on shared folders, other lines). `diff3` merges both without a conflict.
- `qa/round8/laptop/rootfs` still holds the old `access.py`, `intl.py`, `mouse.py`, `accesskeys.py`, `alarms.py`, `powerschemes.py`, `trayconf.py`: do not copy it over again.
- `cpl2/tools/build_assets.py` should write `DIALOG_156.txt` too, if it is ever run again (made with `shell3/tools/dlgdump.py`: desk.cpl 156, main.cpl 99).

## Look at after the build
- Display Properties > Appearance: High Contrast Black, Apply, Windows Standard, Apply. Afterwards `~/.themes` has no `PANELESS-Frame-*` and
  `~/.local/share/themes` no `PANELESS`.
- Mouse Properties > Pointers > Browse, any .cur file, Apply: the arrow on the desktop changes at once and after a log off.
- `paneless-tray` starts once per log on, as before; the shortcuts run inside it.

`tools/map.py` writes `MAP.tsv`.
