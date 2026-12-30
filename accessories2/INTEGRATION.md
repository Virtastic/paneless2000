# accessories2: closing the known gaps of accessories/ and screensavers/

Original pictures, dialog layouts and defaults were read from the Windows 2000 CD image already in the tree
(`whatsthis/src/iso/win2k-full.iso`) by `tools/extract.sh` + `tools/build_assets.py`. Nothing was downloaded, nothing from the CD was
run, and no Microsoft program file is in `rootfs/`: only PNG, text and JSON made from their resources. Personal build: do not publish.

## Merge
1. From the project root, in this order (all apply cleanly alone and in sequence, checked 2026-12-22 10:28):
   `for p in accessories2/patches/*.patch; do patch -p1 < $p; done`
   - `01-accessories.patch` 12 files: the eight programs, `cards.py`, `common.py`, `calcengine.py`, `paneless-import-cards`
   - `02-screensavers.patch` 17 files: savers, `settings.py` (rewritten), blank saver renamed "Default Screen Saver"
   - `03-help-contents.patch` two new books in the Help contents
   - `04-build-stage.patch` `build.sh` copies `accessories2/rootfs`; `chroot-setup.sh` installs it right after `accessories/rootfs`
2. 01, 02 and `rootfs/` belong together: the programs need the pictures and layouts, and the saver Setup dialogs use
   `/usr/lib/paneless-accessories/w2k` and cpl2's `w2kdlg.py`. No file in `rootfs/` exists in any other `rootfs/`.
3. `reviewfix/patches/14` (overwrite prompt in Save As) is kept.
4. Saver settings changed scale and some names (Beziers: Curves/Repeat/Velocity; Mystify: Random/ColorA/ColorB). Nothing in the tree
   ships or writes these files except our own Setup dialogs; cpl2's Display Properties only uses id and name.

## What changed
| Item | Before | Now |
|---|---|---|
| Solitaire, FreeCell | drawn cards | original 52 faces, 12 backs (animated), ghost/X/O, FreeCell king; original Options, Deck, Statistics, Game Number dialogs |
| Media Player | black idle area, dead Favorites and Go, theme icons | Windows Media logo, working Favorites (Add/Organize) and Go, original Radio/Music/Media Guide icons, original Options and Properties |
| Paint | 400x300 | new picture = half the screen each way (600x400 on the Pixelbook), from mspaint.exe; dead items fixed; original dialogs |
| Calculator | C and Escape did nothing, Hex/Oct/Bin typing failed | fixed; Scientific view laid out from calc.exe's template; Statistics box |
| Character Map | Advanced view empty | works (set, Group By, search, go to Unicode); geometry from charmap.exe |
| Sound Recorder | 22 kHz mono only | wave code in `sndwave.py`, formats, Properties and Sound Selection dialogs |
| Help | "Help for this program is not installed" | eight topics (own words), F1 and Help menus open them |
| 3D Text | "Windows 2000" | "OpenGL", Tahoma (value in sstext3d.scr, and the captures) |
| 3D Pipes | flex/textured missing, one pipe at a time | flex, textured, all joints; four pipes grow together in Multiple |
| 3D Flying Objects | flat squares, one style | rounded shaded squares; all styles of the original list |
| 3D Maze | no objects | rat, smiley, OpenGL sign, grey solids that flip the view, Start sign, map overlay, original textures |
| Savers' Setup | approximated | built from each .scr's own template; defaults and ranges from the files |

Compare images: `screenshots/compare-*.png`.

## Tested in the harness (Xvfb, software GL, scale 1; one look at every program and Pipes Setup at scale 2)
- Every menu item and button clicked once (`tools/clicktest.py`). What still "does nothing" only repeats a state or has no visible effect:
  Minesweeper New/Beginner/Marks/Sound; FreeCell Restart of an untouched deal; Paint Copy, Undo/Repeat with nothing to undo, Normal Size when
  already normal, opaque/transparent without a selection; Sound Recorder Copy and Stop while stopped; Media Player Standard and Always on Top;
  Calculator radios already on, and A-F, which are greyed in decimal.
- Every control in nine saver Setup dialogs clicked: each changes a saved setting or opens a dialog. Three display-only pictures in Maze Setup.
- Card pixels against the Solitaire capture: 8 faces, 0 pixels different; robot back 13 (animated part).
- Calculator engine 20 cases, 0 wrong. `tools/test_sndwave.py` 110 checks, 0 failed.
- CPU per saver at 1200x800, own thread, before -> now: Pipes 22.0 -> 1.5 %, Flying Objects 10.0 -> 5.2, 3D Text 2.5 -> 1.7, Maze 1.8 -> 2.2,
  FlowerBox 19.3 -> 5.0. With software GL included: 70.0 -> 22.8, 19.2 -> 14.5, 15.3 -> 11.0, 64.8 -> 51.8, 38.0 -> 15.5.

## Not tested
- A build with these patches, the Pixelbook, its GPU, 2400x1600, xfce4-screensaver running the new savers.
- Real sound: nothing was played or recorded. Check Sound Recorder and Media Player on the device.
- Paint: printing, recent files. Media Player: Organize's Move/Rename/Delete/New Folder, Options Apply, handing a file to a running player.

## Known gaps
- Scientific Calculator and Character Map: no Windows 2000 capture found, so they follow the programs' own layout data and are unconfirmed by eye.
- 3D Pipes starts in Single with elbow joints because sspipes.scr says so; one video labelled Windows 2000 shows a fuller, multi-coloured
  screen, perhaps with changed settings. To start in Multiple, change `DEFAULTS` in `ss_pipes.py`.
- Mystify with Clear Screen off leaves long trails on black instead of drawing over the desktop.
- Marquee: the default user file on the CD has Mode=1, but ssmarque.scr never reads it; its own default is Centered, as in the capture.
- Solitaire, FreeCell and Minesweeper were compared with captures labelled Windows Me; only the Maze start view is from Windows 98.
- Maze textures are smoother than on a 16-bit screen of the time.
- `accessories/INTEGRATION.md` and `screensavers/INTEGRATION.md` still list the old gaps; the WordPad = AbiWord note there is out of date.
