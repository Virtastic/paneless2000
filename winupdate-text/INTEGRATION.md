# winupdate-text: the text of the Windows Update window

## Cause
1. The picture that started this shows the OLD window (`everyday/`). It asked for Verdana at 6pt = 8 px: too few pixels for the letters
   (o looks like a). Its logo fell back to Liberation Sans Narrow. `winupdate/` already replaced it after trial2, so a new build cures that part.
2. The current window still had these faults:
   - Headings used a smoothed Franklin Gothic look-alike. The site asks for Franklin Gothic with no second choice, Windows 2000 does not have
     it, so Internet Explorer drew Arial, 19 px, hard-edged. The real capture on Windows ME shows the same.
   - `PANELESS-Verdana10-*.ttf` was wrong in 62 (regular) and 92 (bold) of 329 letters: v w x y sat 1 px too far left, O Q 1 px too high.
   - The bars in the navigation row were bold and stretched; on the site only the links are bold.
   - The logo's letters were a little thin and "Update" stood 1 px too far right.
   - History split words ("Succe-sful") when the window is narrow.
3. The shared fonts are not the cause. Nothing outside `winupdate/` changes.

## Merge (from the project root, in this order)
```
for p in winupdate-text/patches/*.patch; do patch -p1 < "$p"; done
rm winupdate/rootfs/usr/share/fonts/truetype/paneless-winupdate/{PANELESS-Verdana10-Regular,PANELESS-Verdana10-Bold,PANELESSFranklin-Medium}.ttf
rm winupdate/tools/make-pixel-verdana.py
cp -a winupdate-text/rootfs/. winupdate/rootfs/
```
`build.sh` and `chroot-setup.sh` need no change: `winupdate/rootfs` is already staged, copied and followed by `fc-cache`. If `winupdate/` was
installed on a test machine before, delete the three old fonts there too. Undo = `patch -R` and the old fonts from the previous tree.

| File | What it does |
|---|---|
| `rootfs/.../PANELESS-UpdateHeading-Regular.ttf` | Arial 19 px from the CD as pixels; headings |
| `rootfs/.../PANELESS-UpdateText-{Regular,Bold}.ttf` | Verdana 10 px from the CD as pixels; menu, navigation, footer |
| `patches/01-page-text-and-name.patch` | the new fonts, normal-weight bars, `plain()` = the one place that keeps the old project name out of every text, tooltip, status bar and message |
| `patches/02-log-file.patch` | log is `/var/log/windows-update.log` and holds no old name (was `paneless-winupdate.log`) |
| `rootfs/usr/share/paneless/winupdate/banner-{1,2}x.png` | the logo with its letters fitted to the site's own picture (mean difference 9.2 -> about 3.4 of 255); drawn by us, not copied |
| `patches/03-logo-tool.patch` | the same numbers in `build_assets.py`; it no longer makes the old heading font |
| `patches/04-history-columns.patch` | no column is narrower than its longest word, as in Internet Explorer |

The font names start with `PANELESS ` on purpose: Paint, WordPad, Display and the Fonts folder hide exactly those names.
The polkit vendor already reads Paneless 2000 in the tree, so there is no patch for it.

## Names
A package rebuilt by us shows its Windows name only: marco = Window frames, xfce4-panel = Taskbar, wine-paneless-look = Windows program support
(`OURS` in page.py; add new rebuilt packages there). A version with `+paneless` is never shown. The old name alone becomes "Paneless 2000"; inside
a path or file name it becomes "paneless", so such a path is not the real one on disk (only seen if an update asks about one of our files).

## Tested (harness, 1x = 1024x768, 2x = 2400x1600, tree = current `winupdate/` + this merge)
- `tools/pixelcheck.py FONTDIR refs`: the CD's fonts through FreeType's black-and-white mode equal a real, unscaled Windows 2000 capture: 0 different pixels in 10 lines.
- `tools/verify.py`: 12 text rows of our window (navigation, menu, footer, left column, headings, body, list) against that method: 0 different at 1x and 2x.
  Before the change, at 1x: navigation 142 pixels, headings about 630 to 1300.
- `tools/same.py`: title bar, menus, toolbars, address bar, left column, status bar and message box: 0 pixels changed, 1x and 2x. Body text has the same
  pixels, 2 px higher (Arial's line is 22 px, the old font's 24). Text at 2x is 1x with every pixel doubled.
- Text at 2x: only the scroll bar's dots are not doubled (as before). All 14 views at both sizes looked at (checking, welcome, scanning, pick, critical, windows, driver, review, history, personalize, support, about,
  installing, complete), plus History and Personalize in a 640 px window: nothing clipped, no broken word.
- Old name: our own packages put in the update list, history, details, removal box, changelog and a message: 297 texts drawn, 0 with the old name.
- Each patch passes `patch -p1 --dry-run`.

## Not tested, open
- No unscaled capture of Windows Update on Windows 2000 itself was found. Heading = the site's style sheet + the CD's font list + the Windows ME capture (62% size).
  The gap under a heading is right to about 1 px (that capture cannot tell).
- Not in a built ISO, not on a Pixelbook. The log code was run on a temporary file (no old name in it); no real update was run with it.
- The logo is Libre Franklin fitted letter by letter, so it is very close to the site's picture but not pixel-identical. The site's picture is only in `refs/`.
- For the main session: the shared rule "smooth from 17 px" in `fonts/rootfs/etc/fonts/conf.avail/` does not match Windows 2000 (FontSmoothing is 0 in
  the CD's HIVEDEF.INF; the real 19 px text has two colours only). Not changed, because it affects every program.

## Pictures
`compare-headings.png`, `compare-whole-page.png`, `compare-logo.png` (look at these first), `compare-navigation.png`, `compare-footer.png`, `compare-left-column.png`,
`compare-body.png`, `compare-updates-list.png`. "Windows 2000" rows are drawn from the CD's fonts by the method above; rows named "Real" are captures.
