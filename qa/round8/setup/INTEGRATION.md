# Windows 2000 Setup: every page in the 16 colours of GUI-mode Setup

Appearance only. `setup_engine.py`, `setup-backdrop.py` and `paneless-setup` are not touched.

## What to copy
`rootfs/` holds complete files. The two `.py` files replace those in `installer/rootfs/` and are based on
`setup-wizard.py` sha256 7c3bbff9... and `setup-welcome.py` c2f1924c... (the ones in final12). If either has changed since, merge by hand.

| File | What |
|---|---|
| `usr/local/lib/paneless/installer/setup-wizard.py` | loads the private theme, draws title bar and frame itself (`Frame`: main window, message boxes, list boxes), 16-colour icons, opens exactly where the Welcome page was |
| `usr/local/lib/paneless/installer/setup-welcome.py` | face is exactly #c0c0c0 (was 191,191,191 by rounding; the real screens have 192), white shadow on a greyed X, black inner edge on the default button, buttons 1 px further right, heading in Verdana 17 px without smoothing at 1x, the real wizard picture at 1x |
| `usr/local/lib/paneless/installer/make-theme16` | new build step: writes `theme16/` beside itself from `/usr/share/themes/PANELESS/gtk-3.0` |
| `usr/share/paneless/installer/wizard16/**` | 10 icons: the CD's own 4-bit drawings (same .ico files as today's 8-bit ones) |
| `usr/share/paneless/installer/watermark16-1x.png` | the wizard picture, cut from the real screen in `installer/refs/` |

    cp -a qa/round8/setup/rootfs/. installer/rootfs/

## chroot-setup.sh
1. In the block `qa/round7/setup: our own Setup pages ...`, after the two `chmod` lines:

       chmod 755 /usr/local/lib/paneless/installer/make-theme16
       chmod -R u=rwX,go=rX /usr/share/paneless/installer/wizard16 /usr/share/paneless/installer/watermark16-1x.png

2. Right BEFORE `log "perf: PNG colour profiles, ..."`, because it copies the finished PANELESS theme (after every step that edits it):

       log "Windows 2000 Setup: the theme in 16 colours, for Setup only (qa/round8/setup)"
       /usr/local/lib/paneless/installer/make-theme16 || echo "  !! setup: no 16-colour theme, Setup keeps the desktop's look"

The log must show `make-theme16: 322 files` (the number changes with the theme) and no `!! setup:`. It needs python3-pil and GTK 3, both in the
image, takes 1 s, adds 1.4 MB. It also lets GTK read the result: any fault in a style sheet (also one that comes from PANELESS itself) makes
it stop and remove `theme16`.

## When something is missing
The new look is used only if `theme16/gtk-3.0/gtk.css` and `over.css` load without a fault and `setup-welcome.py` can be loaded; otherwise
the wizard is as before (marco's title bar, desktop colours; one line "normal look: ..." in `$XDG_RUNTIME_DIR/paneless-setup-wizard.log` if the
theme was there but bad). `PANELESS_SETUP_THEME16=/some/dir` points it elsewhere (tests; a folder that does not exist = old look).
The theme is added inside the wizard's process: nothing it starts (wireless window, Help, restart question) inherits it.

## Tests done
(tools in `tools/`; `harness.py` runs the wizard against round 7's fake engine, no disk near it)
* `behave.py` (lists in `logs/`, old-* and new-*; the failed installation also at 2x): real keys and clicks through five courses (quit, Back to Welcome, whole installation, Advanced, failed installation): focus,
  default button, Tab order both ways, texts, which page follows, answers of every box to Enter/Esc/Alt letter/X/Alt+F4, X and keys dead while
  copying, exit codes, what would be started, every request to the engine. Lists of the old and the new wizard are the same except for
  places of controls (Back/Next 1 px to the right, label boxes inside buttons, the clock).
* `diffref.py` (1x, against the two real screens): frame, title bar with text and X, header picture and its line, wizard picture, button line,
  installer icon: 0 pixels different. Button edges the same, only the letters differ.
* `census.py`: at 1x and 2x every pixel of every page and box is one of the 16 colours, except the smoothed heading and the drawn picture
  of the last page at 2x.
* Dragging by the title bar, X pressed/moved away/released outside, window menu, theme missing, theme broken.
* A real installation in my own test machine (final12 ISO, 2x, throwaway 40 GB virtual disk): new files copied in, `make-theme16` run there, Setup
  opened from the desktop icon, quit with Esc and Yes, opened again, all pages by keyboard, X, Esc and Alt+F4 without effect while copying,
  Finish, restart; the disk then started to the logon box with the user and computer name typed in Setup. Pictures: `shots/vm-2x-*.png`.
  (Only the border of lists, a picture in `theme16`, was corrected after that run; it is in the compare pictures and the lists of `behave.py`.)
* `compare-*.png` (looked at one by one): copy, finish, welcome, fields = with the real screens; pages1-3, boxes = before/after.
  In `compare-pages3` the X of "Installing Devices" is grey before and black after only because that page was opened out of turn there.

## Not tested
* The real build (chroot-setup.sh with these lines), the Pixelbook, a touch screen or pen on the new title bar.
* The stock pages after an "Advanced" answer with a real installer; `PANELESS_SETUP_STOCK=1` was only checked by reading (it is handled in
  `paneless-setup`, unchanged, before any of these files is used).

## Still different from the real Setup
* Text is Tahoma; the real pages use MS Sans Serif (wider letters). Title bar and heading fonts are right; a few letters of the heading are 1 px
  narrower than GDI's.
* Last/Welcome page at 2x: the picture is our drawing with smooth edges and full colours in the flag (a doubled bitmap would look coarse).
* The window menu (right click on the title bar), "Wireless Networks" and the restart question keep the desktop's colours: other programs.
* A real product-key style page has a line that stops 10 px before the edges and a Cancel button (Microsoft's first pages, not GUI mode's later ones).

Found on the way, older than this change and left alone: "Next >" has no underlined N on the first page until the focus moves, and Back/Next lose it
after Alt is pressed while copying; PANELESS's scroll bar pattern has a stray dark pixel in every fourth row and column at 2x, and the theme's border round lists
(`assets/frame_inset.png`) is an etched line instead of a sunken edge everywhere on the desktop (both drawn right in `theme16`).
