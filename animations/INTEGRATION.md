# animations/: merge steps

**State, 22 December, 14:25:** patches 01 to 08 are in the tree. **Patch 09 is new and not merged:**
`patch -p1 < animations/patches/09-taskbar-redraw.patch` (one rule in `paneless-fixes.css`; the taskbar no longer uses 10 % of a
processor while nothing happens).

What moves, what was measured and what is open: `MOTION.md`.

## Merge

1. From the project folder, in this order (made against the tree of 22 December, 13:50):
   `for f in animations/patches/0*.patch; do patch -p1 --dry-run < $f || break; done`, then the same without `--dry-run`.
2. Nothing to copy by hand: patch 08 stages everything.
   - `build.sh`: marco debs from `animations/marco/debs` and panel debs from `animations/xfce4-panel/debs` (instead of `taskbar2/`),
     and `animations/rootfs`.
   - `chroot-setup.sh`: a block "animations" after `popups/`, before `wine/`. It must stay after `explorer/`, `winupdate/`, `shell2/`,
     `cpl2/`, `network/` and after the step that makes the 2x pointers (`xcursor-add-2x.py`), and before `perf/` and `updatesafe/`.
3. After the build: `dpkg -l marco xfce4-panel` shows `+paneless14` and `+paneless5`; in a session `GTK3_MODULES` begins with
   `libpaneless-apps3.so` and ends with `libpaneless-effects.so`.

| Patch | Files |
|---|---|
| 01 | Explorer: real flag; real clips for copy, move, Recycle Bin, delete, empty |
| 02 | Search: moving magnifying glass |
| 03 | Windows Update: real flag |
| 04 | Display Properties, Effects: the check box and Fade/Scroll really work |
| 05 | colour of a flashing taskbar button |
| 06 | Wireless and Bluetooth: no bar that runs to and fro |
| 07 | `cplreal/REALITY.md`: two rows |
| 08 | `build.sh`, `chroot-setup.sh` |
| 09 | the taskbar rests when nothing happens |

## Packages (both below `ubuntu0.1`, so security updates still win)

- **marco `1.26.2-4.1build1+paneless14`** (1016: bit 6 of the `_MOTIF_WM_HINTS` functions without CLOSE = greyed X, for Yes/No boxes) = 1001 to 1005 as before, `1006` (this folder), `1007` to `1009` (`keys/marco`, patches of their own), `1014` (dialogs stay away after Show Desktop), `1011` (this folder: no size pointer under menus opened by keyboard), `1010` (this folder: full step for Size and Move with the arrow keys at 2x).
  1006: flying title bar, outline when window contents are not shown, arrow while dragging, busy pointer from the theme, 5 s limit.
  The next marco build starts from `animations/marco/build-marco.sh`.
- **xfce4-panel `4.20.7-1build1+paneless4`** = 2001 to 2006 as before, `2007` (3 flashes), `2008` (at 2x the panel told the window manager
  half the real button position, so title bars flew to the middle of the screen).
  The next panel build starts from `animations/xfce4-panel/build-xfce4-panel.sh`.

## Parts

- `libpaneless-effects.so` (GTK3 module, source beside it): fades, slides, chosen item, life of tooltips. Setting: `~/.config/paneless/menu-effect`
  (`fade`, `scroll`, `none`; no file = fade). `PANELESS_NO_EFFECTS=1` switches it off for one program. GTK4, Qt, Firefox, Thunderbird,
  LibreOffice and Wine programs do not load it: their menus open in one step as before.
- `w2kthrobber.py`: the flag. It loads `throbber-busy-1x.png` and `throbber-busy-2x.png` from `usr/lib/paneless-explorer/res/` and
  `usr/share/paneless/winupdate/ie/`. New artwork with these names replaces them, frames and times are read from the file.
  **Put it into `animations/rootfs`** or stage it later than this folder, else the present files win.
- `w2kclip.py` and `/usr/share/paneless/clips/`: ten clips of shell32.dll and shdocvw.dll, extracted pictures, no Microsoft file.
- Pointers `left_ptr_watch` and `watch`: made from `appstart.ani` and `hourglas.ani` by `tools/make-cursors.py`.

## Tested

In virtual machines, by picture series:
- trial5, 1x: all parts one by one, see `MOTION.md`.
- trial6, 2400x1600 at 2x: the "animations" block of `chroot-setup.sh` was run as it is in the patch, both packages installed, session
  restarted. Seen: starting pointer, hourglass, minimize, restore, maximize and back, menu, Start menu, tooltip with its 5 s, chosen item, combo
  list, flashing button, outline, real delete / Recycle Bin / Empty Recycle Bin of 3000 files each, Explorer's flag.
- Patch 09 on an otherwise unmodified trial6 at 2x: 81 ticks in 8 s before, 0 after, 0 with a window open; same picture to the pixel.
- Patches: dry run clean in order (01 to 08 before the merge, 09 on the tree of 14:23).

## Not tested

- patch 09 together with patches 01 to 08 in one session, and at 1x
- a full build; real hardware (timing and smoothness on the Pixelbook, battery)
- Wireless and Bluetooth progress (no radio in the virtual machine)
- 1007, the keyboard focus part: only built in, tested by its own session
- touch, several screens, screen magnifier
- everything marked "not measured" in `MOTION.md`

## Seen on the way

After a test moved 3000 files to the Recycle Bin and ended in the middle of emptying it, `gvfsd-trash` (Ubuntu's own) went into a loop:
one processor busy and thousands of lines a second in the system log, until it was stopped. Seen once; not looked into.

Leave out one part: without patch 08's lines for the packages the old marco and panel stay; without `68paneless-effects` no fades.
