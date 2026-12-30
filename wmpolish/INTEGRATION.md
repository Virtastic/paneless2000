# wmpolish: Win2K window (system) menu + 3 px fixed-window frames

## What it does
1. **System menu** (Alt+Space or a click on the title-bar icon): marco patch `marco/1002_paneless-win2k-window-menu.patch`,
   applied on top of helpbtn's 1001.
   - Normal windows: Restore, Move, Size, Minimize, Maximize, separator, **Close  Alt+F4** (bold default item).
     Unavailable items are greyed (embossed), not removed. Maximized: Restore on; Move, Size, Maximize greyed.
   - Dialogs (no min/max): Move, [Size if resizable], **Close  Alt+F4**.
   - Removed: Roll Up, Always on Top, workspace items, "Move Titlebar Onscreen". Nothing for desktop/dock/splash.
   - Win2K metrics: 3 px frame, 10x10 Marlett-style glyphs at x=5, text at x=25, 17/20 px rows,
     9 px separator inset 4 px, Alt+F4 column. Labels are hard-coded English ("Restore", "Size"), so
     theme-fixes' marco-win2k.mo is no longer needed for these two strings (harmless to keep).
   - Position: the caption's bottom-left (on the 1 px line under the caption, inner edge of the left border), the same for the keyboard and the mouse.
     This also fixes stock marco's wrong click position at 2x.
2. **Frames**: `fix-frames.py` gives non-resizable windows and dialogs (frame_style_set resize="none") a 3 px frame
   with the caption at (3,3). Resizable windows keep 4 px. All captions become 18 px, as in Win2K: the client area
   starts at y=23 on resizable windows and y=22 on fixed ones (the old 19 px caption was 1 px too tall).
   It is idempotent and edits metacity-theme-1.xml and -3.xml. Review diffs are in `theme-1.diff` and `theme-3.diff`.

## Chroot-setup change (replace the helpbtn block in chroot-setup.sh, around line 175)
```bash
log "helpbtn + wmpolish: Win2K '?' button, system menu, 3 px fixed frames (patched marco +paneless2)"
if apt-get "${APT[@]}" install -y -qq --allow-downgrades "$S"/wmpolish/debs/*.deb >/dev/null; then
  apt-mark hold marco marco-common libmarco-private2 >/dev/null   # keep the patched marco across updates
else
  echo "  !! patched marco not installed; stock marco draws dialogs without the ? button"
fi
cp -a "$S/helpbtn/rootfs/." /
python3 "$S/helpbtn/make-theme3.py" "/usr/share/themes/Redmond97 Millennium"
python3 "$S/wmpolish/fix-frames.py" "/usr/share/themes/Redmond97 Millennium"   # after make-theme3.py
cp -a "$S/whatsthis/rootfs/." /    # authentic Win2K What's This? texts (whatsthis/)
glib-compile-schemas /usr/share/glib-2.0/schemas
```
That is: the debs now come from `wmpolish/debs` instead of `helpbtn/debs`, and one `fix-frames.py` line is added after
make-theme3.py. Everything else is unchanged.

## build.sh staging (next to the helpbtn rsync, line 80)
```bash
rsync -a --exclude screenshots --exclude tools --exclude refs --exclude 'compare-*.png' --exclude '*.diff' "$HERE/wmpolish/" "$STAGE/wmpolish/"
```

## Debs
`debs/` holds marco, marco-common and libmarco-private2 at 1.26.2-4.1build1+paneless2, with `debs/SHA256SUMS`.
They were rebuilt with `build-marco.sh` (helpbtn's script plus patch 1002 and the version bump), unprivileged under bwrap with
SKIP_APT=1 FAKEROOT=1 against the Ubuntu 26.04 userland. To rebuild in the chroot as root: `bash wmpolish/build-marco.sh`.

## Verification (Xvfb, helpbtn/tools/run.sh harness, deb binaries)
- `tools/flow.sh 1` and `tools/flow.sh 2` (2x): 11/11 pass each, run with the extracted .deb binaries.
  The flow covers Maximize, Restore, Esc, Minimize via Alt+Space mnemonics; icon-click menu; Close; dialog keyboard Move and Close;
  resizable-dialog Size. The marco pid is unchanged throughout, and the log has no CRITICAL, segfault or assert.
- Menu vs reference (functionx Calculator menu, 1x): 16821 palette pixels compared, 7 differ.
  Those 7 are one anti-aliasing difference in "C" of Close, plus 1 corner pixel where the GIF quantised #404040 to black.
  Layout, glyphs, separator, Alt+F4 and highlight rows match exactly.
- 2x: frame and glyph column are an exact 2x2 doubling of 1x, apart from 4 px at the top-right corner.
  Text is rendered natively. Frame extents at 2x are exactly double (6/44 fixed, 8/46 resizable).
- Frames vs real Win2K (palette-colour structural diff): Run 0, Display Properties 0, Notepad caption 0,
  Calculator borders 0.
- Compare sheets: `compare-menu-normal.png`, `compare-menu-resizable.png`, `compare-menu-dialog.png`,
  `compare-menu-2x.png`, `compare-frame-{run,display,notepad,calc}.png` (before | ours | real, with x4 zooms).

## Known gaps (not addressed)
- Win2K's caption gradient ends where the caption buttons start (solid colour behind them). The theme ramps across the full width.
- An icon-less dialog still opens the menu when the left end of its caption is clicked.
- Whether a Win2K dialog menu has a separator before Close is not confirmed by an image (refs/SOURCES.md).
- Calculator in the real Win2K screenshot shows a greyed Maximize button. Our test window gets none, which is dlgbuttons' policy and unchanged here.
