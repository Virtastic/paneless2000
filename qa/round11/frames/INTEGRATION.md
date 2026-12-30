# Round 11, frames: how to merge
Patches against release 6, in this order, from the project root: `for p in qa/round11/frames/patches/[01]*.patch; do patch -p1 < $p; done`
(checked with `tools/check.sh`: clean in sequence, `bash -n`, `py_compile`). Then copy the binary files of `patches/BINARIES.txt` from
`rootfs/<same path>` to `<same path>` (the folder `rootfs/` here is kept by module, exactly like the project).

| Patch | Modules | What |
|---|---|---|
| **00-freeze-on-minimize** | `animations` | **Fault of release 6, can be merged alone:** `libpaneless-effects.so` could freeze the whole desktop when Minimize was chosen in a window's menu (REPORT.md). Source, `tools/build-so.sh` (`-lXrender`) and the binary belong together |
| 01-marco-paneless11 | `animations/marco`, `build.sh` | marco `1.26.2-4.1build1+paneless11` = all of +paneless10 (1001 to 1011) and 1012 greyed Maximize, 1013 a program's own entries in the system menu. build.sh takes `+paneless11` and names xfdesktop4 +paneless2 |
| 02-greyed-maximize-artwork | `fidelity4` | `fix-caption-gradient.py` writes the greyed Maximize into the theme (needs 1012; harmless without it) |
| 03-command-prompt | `cmd` | `paneless-console` puts Edit, Defaults and Properties into marco's system menu; close sign 1 px |
| 04-sound-recorder | `accessories` | the caption's buttons |
| 05-internet-explorer | `logon-browser`, `rootfs`, `oesweep` | userChrome.css and `paneless-version` `paneless-ie5-4` (Firefox copies the new files into old profiles); `usr/share/paneless/ie5/*` lies in `rootfs/` AND `oesweep/rootfs/`: both are in the patch and in step |
| 06-help | `everyday` | Help window and start page |
| 07-search-bar | `shell2`, `explorer` | Search bar and Search Results |
| 08-explorer-folders | `explorer` | toolbar, web view heading, names under icons, focus frame |
| 09-small-ones | `apps2` | WordPad's hatch |
| 10-xfdesktop-paneless2 | `dragicons/xfdesktop` | xfdesktop4 `4.20.1-1ubuntu2+paneless2` = 3001 unchanged and 3002 |

## Binary files (90, `patches/BINARIES.txt`)
- `animations/rootfs/usr/local/lib/paneless/effects/libpaneless-effects.so` (replaced; mode 755; built by `tools/build-effects.sh`).
- `animations/marco/debs/`: three packages +paneless11 and `SHA256SUMS` (replaces the old one; the +paneless10 packages may stay, build.sh picks by name).
- `dragicons/xfdesktop/debs/`: two packages +paneless2. **Delete the two +paneless1 packages there**: build.sh copies the whole folder.
- `everyday/rootfs`: fonts `PANELESS-Help{Heading,Links,Small}.ttf`; `help/topics/images/start-{logo,people,line}.png`; `help/tree/home.png` (new);
  `help/tb/*.png` (22, replaced: the CD's hhctrlui.dll). Made by `tools/make-help-start.py`.
- `explorer/rootfs/.../res/tb/*.png` (35, replaced: browseui.dll; made by `tools/make-explorer-toolbar.py`), `res/webview-banner.png` (replaced, `work/banner.py`).
- `shell2/rootfs/.../search-banner{,@2}.png` (replaced, now 132x50; `shell2/tools/make_resources.sh` is patched to match).
- `apps2/rootfs/usr/share/icons/Win2K`: `apps/paneless-hh.png` (16, 32, 48, each also @2), `places/paneless-search-results.png` (16, 32, each also @2; `tools/make-search-icon.py`). New names, nothing replaced.
- `iefonts/rootfs/usr/share/icons/Win2K`: Internet Explorer's window icon (16, 32, 48, each also @2; `tools/make-ie-window-icon.py`).

`explorer/tools/make_resources.py` still writes the hand-tinted hot pictures: after running it again, run `tools/make-explorer-toolbar.py` after it.
No longer used, may stay: `everyday/.../w2klogo.png`, `shell3/.../start-arrow.png`.

## Texts that name the old versions
`chroot-setup.sh` line 190 (comment), `CLAUDE.md` lines 159 and 160, `animations/INTEGRATION.md` lines 18 and 35, `dragicons/INTEGRATION.md` line 11.
`fidelity4/INTEGRATION.md` section 6 (design) is now built, with one difference: the theme draws the greyed Maximize as marco's "unstick" button, which Windows 2000 has no use for.

## Rebuilding the packages
`animations/marco/build-marco.sh` and `dragicons/xfdesktop/build-xfdesktop.sh` as before; from here `tools/build-marco-test.sh` and `tools/build-xfdesktop-test.sh`
(private build root, sources from the project, no download).

## Installed machines
Both packages have higher versions than release 6 and still sort below an Ubuntu security update (`1.26.2-4.1ubuntu...`/`4.20.1-1ubuntu2.1`).
The new marco, xfdesktop and `libpaneless-effects.so` run after the next logon. Theme, `paneless-console` and marco belong together: with the old marco Maximize is drawn as before and the console's own entries are missing, nothing breaks.
