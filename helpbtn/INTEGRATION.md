# helpbtn: Win2K "?" (context help) caption button + What's This?

Real Win2K draws `? X` on property sheets, the Run dialog and Properties sheets (refs/, see refs/SOURCES.md). The
previous dlgbuttons pass showed that stock marco cannot draw it. This folder adds it with a small marco patch, a
derived theme file, and a shared Python helper.

| Window | Real Win2K | PANELESS before | PANELESS with helpbtn |
|---|---|---|---|
| Property sheets: every `apps/paneless-cpl` Sheet, which covers all cpl2 applets, Taskbar and Start Menu Properties, and Folder Options | `? X` | `X` | `? X` |
| Run | `? X` | `X` | `? X` |
| Drive Properties (branding), file/folder Properties (explorer props.py) | `? X` | `X` | `? X` |
| cpl2 template sub-dialogs (`w2kdlg.dialog`) | `? X` only if the template has DS_CONTEXTHELP | `X` | same rule, read from the Win2K resource (e.g. Add Input Locale: `? X`; Settings for StickyKeys: `X`) |
| About, Getting Started, Shut Down, Log Off, message boxes | `X` | `X` | `X` (pixel-identical to before) |
| Normal windows (Notepad, ...) | `_ □ X` | `_ □ X` | `_ □ X` (pixel-identical to before; a NORMAL window that asks for help still gets no `?`) |

Evidence:
- `screenshots/compare-*.png`: before (stock marco) | ours | real, with a 4x zoom of the buttons.
- `screenshots/compare-whatsthis.png`: our popup at 1x and 2x next to Microsoft's Win2K capture.
- Raw grabs are in `screenshots/{before,ours,ours-2x}/`.

## How it works
1. **marco patch** `marco/1001_paneless-context-help-button.patch`, applied to Ubuntu 26.04's `marco 1.26.2-4.1build1`:
   - marco already has a fully wired "appmenu" button that it never shows. The patch shows it, as `?`, for windows that meet all of these:
     - `_NET_WM_CONTEXT_HELP` is in `WM_PROTOCOLS`. This is the KWin/xfwm4/Qt convention, so Qt dialogs get the button too.
     - The window has no Minimize and no Maximize. This is Windows' WS_EX_CONTEXTHELP rule.
     - The window type is NORMAL, DIALOG or MODAL_DIALOG.
   - Clicking `?` does two things:
     - It sends the standard `WM_PROTOCOLS` / `_NET_WM_CONTEXT_HELP` ClientMessage. Qt handles this natively.
     - It sets `_PANELESS_CONTEXT_HELP` (CARDINAL, the timestamp) on the client window. GTK3 drops unknown `WM_PROTOCOLS` messages, so GTK clients watch this property instead.
   - The tooltip is "Help".
   - It also fixes an upstream bug: the appmenu pressed state checked `CLICKING_MENU`, so the button never looked pressed.
   - 8 files, +83/-3 lines.
2. **Theme**: `make-theme3.py THEME_DIR` writes `metacity-theme-3.xml`, which marco prefers over -1.
   - It is a copy of the final `metacity-theme-1.xml` plus two additions:
     - The `appmenu` normal and pressed buttons, from a pixel dump of the real Win2K button. They carry `version=">= 3.5"` and sit in `normal_focused_style`, so every style inherits them.
     - Empty shade/above/stick buttons, which format 3 requires.
   - The buttons are vector rectangles in the same format as fonts/marco-vectorize-buttons.py, so they are crisp at 2x.
   - The `?` uses Maximize's cell offset, so it sits 2 px left of Close, as in Win2K.
3. **Button layout**: `button-layout='menu:appmenu,minimize,maximize,close'` goes in `rootfs/.../90_paneless.gschema.override`. The patch for this is `patches/rootfs-helpbtn.patch`.
4. **Helper** `rootfs/usr/lib/python3/dist-packages/paneless_helpbtn.py`. It works under `python3 -I`.
   - `enable(gtk_window)` appends the protocol after realize, using its own libX11 connection through ctypes.
   - It watches the property and then enters Win2K What's This? mode:
     - The pointer becomes the `help` cursor (Chicago95 has one) and all input is grabbed. The dialog's own Esc and click handlers never see these events.
     - The next click on a control shows the popup.
     - Esc or a click outside the window cancels the mode.
     - Shift+F1 also enters the mode.
   - The popup text comes from `set_help(widget, text)`, then the widget's (or an ancestor's) tooltip. Otherwise it shows Win2K's own "No Help topic is associated with this item."
   - The popup was measured on Microsoft's Win2K capture:
     - #ffffe1 background, 1 px black border plus a 1 px #c0c0c0 inner line, Tahoma 8, text inset 18/8/9/8 px.
     - A 6 px 50% checkerboard shadow to the right and bottom. It is cut into the window shape, so the desktop shows through as on Win2K.
     - It opens centred just above the click. Any click or key closes it.
5. **App patches** (`patches/*.patch`, each guarded by `try: import paneless_helpbtn`):
   - apps Sheet (all sheets)
   - cpl2 `w2kdlg.dialog` (DS_CONTEXTHELP rule)
   - startmenu Run
   - branding drive properties
   - explorer props.py

## Merge steps
From the project root (all patches dry-run clean against the current tree):
```
for p in helpbtn/patches/*.patch; do patch -p1 < "$p"; done
```
In `chroot-setup.sh`, put this right after the theme-fixes block (`bash "$S/theme-fixes/apply.sh"`). Nothing later in the script touches the marco theme.
```
log "helpbtn: Win2K '?' caption button (patched marco, theme-3, What's This? helper)"
apt-get "${APT[@]}" install -y --allow-downgrades "$S"/helpbtn/debs/*.deb   # prebuilt, see below
apt-mark hold marco marco-common libmarco-private2      # an Ubuntu SRU (…build2) would otherwise replace it
cp -a "$S/helpbtn/rootfs/." /
python3 "$S/helpbtn/make-theme3.py" "/usr/share/themes/Redmond97 Millennium"
```
- If metacity-theme-1.xml is changed later, re-run make-theme3.py, because -3 is a copy of it.
- The schema override needs the existing `glib-compile-schemas` run. If the rootfs/ copy comes after that run in your order, run it again.

**Debs.** `debs/*.deb` (version `1.26.2-4.1build1+paneless1`, sha256 in `debs/SHA256SUMS`) were built with `build-marco.sh`. I built them unprivileged inside the Ubuntu 26.04 userland with its own toolchain and -dev packages. Two builds gave bit-identical .debs (`SOURCE_DATE_EPOCH` is fixed).

**Rebuild in the chroot instead.** Replace the `apt-get install` line above with:
```
bash "$S/helpbtn/build-marco.sh" /tmp/helpbtn-debs && apt-get install -y --allow-downgrades /tmp/helpbtn-debs/*.deb
```
- The script uses the exact Ubuntu source shipped in `marco/source/` (sha256-checked), so it needs no deb-src.
- It installs the Build-Depends with apt, which is its only network use.
- It runs `dpkg-buildpackage -b`, then purges exactly the packages it installed.
- I tested it with `SKIP_APT=1 FAKEROOT=1`, because I could not use apt or sudo here. The apt install/purge path itself has not been run.

**Degrades safely.** Stock marco with the theme-3, the new layout and the patched apps is pixel-identical to today: no `?`, nothing else changes. I tested this.

## Testing (Xvfb + bwrap, no sudo; never touches the VM or real disks)
- `tools/run.sh`: the dlgbuttons harness, plus:
  - `MB=` points at the marco binaries to test (the user-prefix build or the extracted .debs), `MARCO=stock` uses the image's own marco, `TH=` picks the theme dir.
  - The `helpbtn/rootfs` overlay goes on `/`.
  - `geom` and `help TITLE` commands, the second of which clicks the `?`.
- `tools/survey.sh`: every dialog, printing its type, MWM hints and whether `WM_PROTOCOLS` contains CONTEXT_HELP.
- `tools/flow.sh`: open, `?`, click a control, grab, click to close, `?`, Esc, click. It checks that marco is still alive.
- `tools/check2x.py`: the 1x vs 2x button-pixel check.
- `tools/mkcompares.sh`, `tools/compare.py`: build the compare images.
- `tools/mkpatches.sh` + `tools/edits.py`: regenerate the patches.
- `tools/env.sh`, `tools/resolve.py`: the unprivileged build environment, made from Ubuntu -dev debs extracted from archive.ubuntu.com.

Results, all with the patched marco from the final .debs and the theme from the scratch build tree:
- **Pixel-exact `?`.**
  - Ours vs the guidebookgallery dump: same 16x14 frame, same glyph rows, 2 px gap to X.
  - The pressed state is the Redmond97 sunken frame with the glyph moved by (1,1).
  - At 2x (GDK_SCALE=2, window-scaling-factor 2), every button pixel is an exact 2x2 doubling of 1x. There were 0 mismatches on Display, Run, file Properties, Notepad, winver and the normal demo.
- **Unaffected windows.** winver, Getting Started, Shut Down, Log Off, message box, StickyKeys, Notepad and the NORMAL demo window that asks for help are 0 pixels different from stock marco + theme-1 + the old layout.
- **Click flow** (Taskbar, Folder Options, Power, demo dialog, at 1x and 2x):
  - The popup shows the `set_help` or tooltip text, or "No Help topic…".
  - The clicked checkbox is not toggled while in help mode.
  - The popup closes on click.
  - Esc cancels the mode without closing the dialog, and the next click works normally.
  - marco stayed up throughout, with no warnings from the theme loader.

## Not done / noticed
- **Help texts.** Win2K's per-control What's This? texts are not populated. Most PANELESS controls have no tooltip, so they show the authentic "No Help topic is associated with this item." Owners can add `paneless_helpbtn.set_help(widget, "…")`, ideally with the original Win2K strings.
- **shell2 Open With** has no `?`. I was not sure Win2K shows one there, so I left it alone.
- **Help cursor.** I set the help cursor but did not check it visually: Xvfb grabs don't include the cursor.
- **Button group sits 1 px too far left on dialogs** (pre-existing, theme-fixes territory). Real Win2K non-resizable dialogs have a 3 px frame (SM_CXDLGFRAME), while Redmond97 uses the 4 px normal frame for dialogs. You can see it in the zoom strips of compare-display/compare-run. The `?`-to-`X` spacing is exact.
- **Alt+Space menu.** The window menu on dialogs still lists Roll Up / Always on Top (dlgbuttons note).
