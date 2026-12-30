# Sources

## Icon art (the only file downloaded)

| What | URL |
|---|---|
| **"All Windows 2000 icons in .ico format"**: every icon extracted from every `.exe`, `.dll` and `.cpl` of a clean Windows 2000 Professional **SP4** (English) install, extracted with `wrestool` (icoutils), with the original folder structure kept (`WINNT/system32/shell32.dll_14_32.ico` = shell32.dll, RT_GROUP_ICON resource 32) | Item page: https://archive.org/details/icons_win2k_sp4_en |
| Downloaded archive (1,616,729 bytes, 2,017 `.ico` files) | https://archive.org/download/icons_win2k_sp4_en/icons_win2k_sp4_en.zip |
| SHA-256 of the zip | `66dde4827d3b21b36dbebef5a902dc1ba4ce8f729078461ca888148d5e6004e8` |

The 111 `.ico` files the theme uses are copied, unmodified and in the same folder layout, to
`sources/icons_win2k_sp4_en/`. The theme can be rebuilt offline with
`python -I tools/build_theme.py sources/icons_win2k_sp4_en theme/Win2K` (needs Pillow).

Authenticity check of the dump (frame bit depth, read from each frame's BITMAPINFOHEADER):
3,189 frames are 4-bpp, 744 are 8-bpp, 226 are 1-bpp and 12 are 32-bpp. Every 32-bpp frame belongs to SP3+
add-ons (Automatic Updates `wuauclt.exe`/`wuaucpl.cpl`/`wuaueng.dll`) or to `osk.exe`. The build
always picks the deepest frame that is **≤ 8 bpp** for each size, and none of the selected icons fell back to a 32-bpp frame
(see the "native frames used" column in `theme/Win2K/BUILD-LOG.tsv`). Sizes are 16/32/48 only. There are no XP Luna icons.

## Archive.org search/metadata calls used for discovery (no files downloaded)

* `https://archive.org/advancedsearch.php?q=title:(windows 2000 icons)&fl[]=identifier,title,item_size&output=json`
* `https://archive.org/metadata/icons_win2k_sp4_en`
* `https://archive.org/metadata/automatic-updates-102`
* `https://archive.org/metadata/windows_2000_icons___system_by_hamidrb_d5662b8`

Candidates considered and rejected:

| Item | Why rejected |
|---|---|
| https://archive.org/details/automatic-updates-102 ("Windows 2000 (Icons Pack)") | Same Win2K icons, but renamed by applet ("Accessibility Options_110.ico") so the resource IDs are lost. The SP4 dump is more complete and traceable. |
| https://archive.org/details/windows_2000_icons___system_by_hamidrb_d5662b8 and the other `hamidrb` / `matthewsp` DeviantArt mirrors | Fan-made "Win2K-style" icons, not original Microsoft resources |
| https://archive.org/details/retro-windows-icons | A mix of Windows versions, not Win2K-specific |
| Full Windows 2000 ISO images on archive.org | Not needed: the SP4 icon dump already contains `shell32.dll`, `explorer.exe`, all `.cpl` applets and the accessories |

## Not found / known gaps

* **`iexplore.exe` is not in the dump** (its `Program Files/Internet Explorer/` folder holds only the Connection Wizard). The IE5 "e" comes from `shell32.dll` resource 512 and `mshtml.dll` 2660/2661, which are the same artwork.
* **Battery-level tray icons**: there is no `batmeter.dll` in the dump and no level-indicating battery icons in `stobject.dll`, `powercfg.cpl` or `batt.dll`. Only the plug (stobject 200), plug+battery (powercfg 202), battery (powercfg 201, 32 px only) and battery device (batt.dll 2) exist. Discharge levels therefore stay on Idk2k.
* **Toolbar action icons** (Back, Forward, Up, Cut, Copy, Paste, Undo, Delete, Views...) were bitmap strips in `browseui.dll` and `shell32.dll`, not icon resources, so they are not in the dump. Idk2k's Win98 versions are kept.
* No Windows 2000 equivalents exist for the puzzle games, LibreOffice, GIMP, PDF viewer, weather or Bluetooth (IrDA "Wireless Link" is used for Bluetooth).

## Theme base

* MENT2K by User738git, https://github.com/User738git/MENT2K (local clone `/var/tmp/paneless-build/src/MENT2K`, commit `711173f`). `Icons/Idk2k` is forked from SE98. The overlay inherits from it and does not modify it.

The icon artwork is © Microsoft Corporation. It is used here for a personal, non-redistributed build, as the owner requested.
