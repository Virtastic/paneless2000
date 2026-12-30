# Round 10, area "programs": how to merge

Current tree = release 5. Run from the project root.

## 1. Patches
`for p in qa/round10/programs/patches/*.patch; do patch -p1 < $p; done`

They apply on the current tree, and also after the patches of `shell`, `look`, `system` and `consoles` as those stood on 2026-12-24, 07:45. The other areas' own patches clash with each other at that time (`look` 04 and 11 with `shell` 01, 03 and
`consoles`; `system` 04 in `winnet`): merge those by hand, mine do not touch the failing lines.
- 01 programs table (accwiz, sysedit, eudcedit), file types (.vcf, .mht, .shs, .acw), one line in Help's contents
- 02 Accessibility Wizard: `paneless-cpl2`, `mouse.py` (new pointer schemes), Start menu entry, `hdwwiz.py` (header colours)
- 03 Address Book alone, Find People, business cards: `oedialogs/rootfs` AND `rootfs/` (both are in the patch); no start picture when only the Address Book is opened: `45-sendrecv.sys.mjs`
  in `oexpress/rootfs` AND `rootfs/`, `apps2` `paneless-outlook-express`; search assistant's People link
- 04 Internet Explorer's Page Setup: `oesweep/rootfs` AND `rootfs/` (both are in the patch)
- 05 FreeCell games -1 and -2
- 06 `C:\AUTOEXEC.BAT`: its SET and PATH lines count for Windows programs
- 07 scraps: Explorer, WordPad, desktop module (**C: build it again**, section 3)
- 08 `games/icons/SOURCES.md`

## 2. New files (`qa/round10/programs/rootfs/`): which module they go to
| Files | Module |
|---|---|
| `usr/lib/paneless/cpl2/accwiz.py`, `usr/share/paneless/cpl2/dlg/accwiz`, `usr/share/paneless/cpl2/img/accwiz-*`, `usr/share/icons/Windows-Standard-*`, `usr/share/icons/Windows-Black*`, `paneless-accwiz.desktop` | `cpl2/rootfs` |
| `usr/share/icons/Win2K/**` (apps: paneless-accwiz, -sysedit, -eudcedit; mimetypes: application-x-ms-shs, text-vcard, application-x-mimearchive) | `apps2/rootfs` |
| `usr/share/paneless/oe/modules/62-wabstart.sys.mjs`, `paneless-wab.desktop` (this one only in `oedialogs/rootfs`) | `oedialogs/rootfs` **and** `rootfs/` |
| `usr/share/paneless/oe/install/chrome/icons/default/oewab*.png` | `oexpress/rootfs` **and** `rootfs/`; the build copies `install/chrome` to /opt/thunderbird/chrome |
| `usr/share/paneless/ie5/page.xhtml`, `page.js` | `oesweep/rootfs` **and** `rootfs/` |
| `usr/local/bin/paneless-mht`, `paneless-mht.desktop`, `usr/share/mime/packages/paneless-round10.xml` | `linuxapps/rootfs` |
| `usr/lib/paneless-explorer/scraps.py`, `usr/local/bin/paneless-scrap`, `paneless-scrap.desktop` | `explorer/rootfs` |
| `usr/local/lib/paneless/deskmenu/paneless-scraps.h` | `deskmenu/rootfs` |
| `w2k/pixfont.py`, `w2k/sysedit.py`, `w2k/eudcedit.py`, `paneless-sysedit`, `paneless-eudcedit` and their .desktop files | `accessories/rootfs` |
| `usr/share/paneless/cpl2/dlg/sysedit`, `dlg/eudcedit`, `usr/share/paneless-accessories/eudcedit`, `help/topics/eudcedit.htm` | `accessories2/rootfs` |
| `usr/local/share/paneless/admintools/icons/*/sysedit*.png` | `admintools/rootfs` |
| `usr/share/fonts/truetype/paneless/PANELESS-System.ttf` | `fonts/rootfs` |
| `games/icons/{32x32,48x48,64x64}/{homm3,warcraft2}.png` (in `qa/round10/programs/games/icons`) | `games/icons`; the originals in `tools/icon-src/` to `games2/icons/source/` |

## 3. Watch out for
- **System Configuration Editor needs `mdi.py`** of the area `consoles` of this round (`usr/local/lib/paneless/admintools/mdi.py`). Without that merge: copy the file.
- **`libpaneless-deskmenu.so`**: the shipped file must be built from the source after ALL patches (area `shell` changes the same file). chroot-setup.sh
  builds it from the folder where `paneless-scraps.h` lies, so the build needs no new line. By hand: `animations/tools/broot`, the gcc line at the top
  of the source. Tried with shell's patch: compiles without a warning.
- `/usr/local/bin/*` of section 2 must be executable (they are; `cp -a`).
- The mime database, the desktop database, the icon and the font cache must be built after these files (chroot-setup.sh does that at its end).
- "PANELESS System" is the CD's System font as TrueType, for sysedit only; font lists hide it because of its prefix.
- `private characters` are the user's own files: `~/.local/share/fonts/*.TTE` and `~/.config/fontconfig/conf.d/60-private-characters.conf`. Nothing for all users.
- Build tools: `tools/build_*.py` (they read the CD's files from `inv/x`; `build_accwiz.py` wants `std-cursors.md5` = the stock pointers' sums).
- An update of installed machines (`update/`) carries all of it: only new files and changed files of ours, no new Ubuntu package.
