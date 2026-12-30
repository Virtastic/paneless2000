# taskbar2: Start button, menu metrics, system menu on taskbar buttons

## Merge (from the project root, in this order)

1. Already merged: `patches/merged/01-start-button.patch`.
2. `patch -p1 < taskbar2/patches/02-menu-metrics.patch`: theme CSS, the GTK modules of theme-fixes/, deskmenu/ and keys/, paneless-console.
3. `patch -p1 < taskbar2/patches/03-build-debs.patch`: build.sh stages this folder's debs (marco +paneless5, xfce4-panel +paneless3); comments in chroot-setup.sh.
4. `cp -a taskbar2/files/. .`: the three built modules and 12 menu bitmaps (arrow, check, bullet; 1x and 2x).

Take 2, 3 and 4 together. With the new theme, marco +paneless4 adds the menu frame twice (3 px too much on each side), and
xfce4-panel +paneless3 needs marco +paneless5 for the right place and the right entries of the menu.
If a patch no longer applies because the tree moved: `taskbar2/tools/mkpatches.sh` compares the tree with `taskbar2/work/b`; bring the newer
file into `work/b` first, or the patch takes the newer change out again.

## Rebuilding the debs

`taskbar2/marco/build-marco.sh` and `taskbar2/xfce4-panel/build-xfce4-panel.sh`, in the build chroot like the earlier ones. They take sources and older
patches from helpbtn/, wmpolish/, games2/, hidpi2/ and tray/, so keep those folders. The next marco build must carry 1001-1005, the next panel build 2001-2006.

## Rules for later work

- A program with menu CSS of its own must set padding 3px at the top and bottom: GtkMenu leaves the border out.
- `-gtk-icon-source: url(x.svg)` is blurred at 2x; use a PNG and its `@2.png` in `-gtk-scaled()`.
- A home folder from before part 1 keeps the old `~/.config/paneless/panel-start-button.css`: replace it to see the new Start button there.

## Tests

`tools/start.sh 1|2` starts the test desktop; then `startbutton.sh`, `taskmenu.sh`, `taskmenu2.sh`, `restoreloop.sh`, `menus.sh`, `paint.sh`, `empty.sh`, `console.sh`.
`paint.py`, `kinds.py` and `film.c` are expected in /var/tmp/paneless-tray/w (film compiled there).
