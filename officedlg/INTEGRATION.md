# officedlg: save question, wording, file types and font sizes of Word, Excel and PowerPoint

## Merge
From the project root:
1. `patch -p1 < officedlg/patches/0001-filedlg-type-names.patch` (Save As box shows `(*.doc)` instead of `(.doc)`)
2. `patch -p1 < officedlg/patches/0002-office-launchers-load-module.patch` (paneless-office, soffice, libreoffice load the module)
3. `patch -p1 < officedlg/patches/0003-build-officedlg.patch` (build.sh stages `officedlg/rootfs`; chroot-setup.sh copies it after office-word)

Order: after office/, office-excel/, office-ppt/ and office-word/, before updatesafe. The module is appended to `GTK3_MODULES`, so
`libpaneless-apps3.so` stays first; it then stands behind `libpaneless-effects.so`. Tried once in Word: both load, the save question works.

## What is in it
| File | Does |
|---|---|
| `sfx/ui/querysavedialog.ui` | the save question. Replaces a package file; `paneless-reapply --build` should divert it like the others |
| `program/resource/en_US/LC_MESSAGES/*.mo` | texts, built by `tools/make-strings.py`. `sd.mo` includes office-ppt's: run the script again when that one changes |
| `share/registry/res/paneless-officedlg.xcd` | file type names only (`tools/make-filters.py`); internal filter names and default formats are unchanged. updatesafe's `30-libreoffice-start` does not know this folder |
| `officedlg/libpaneless-officedlg.so` | prebuilt GTK module (source beside it, `tools/make-module.sh`); works only inside soffice, `PANELESS_OFFICEDLG=0` = off |

The button ids `yes`, `no`, `cancel` in the .ui file set the order on screen; the answers are -8 save, -9 discard, -6 stay. Do not rename them.
The .ui texts need a real locale: with `LC_ALL=C` the stock texts appear.

## Check after the build
Type in Word, press Alt+F4: title "Microsoft Word", Yes / No / Cancel. Esc stays, N closes without saving, Y saves.

## References
Real Word 2000 pictures from csun.edu in `refs/`: save question, Print, Save As. None found for Tools > Options, Find, or any Excel or
PowerPoint box; those are in `shots/` without a comparison. The quotes in Excel's and PowerPoint's question follow the task's wording.

## Open
- PowerPoint: after a click near the middle of an empty title, each typed letter replaced the one before. Also with this module off and with
  no GTK modules at all; a click further left was fine. Cause unknown; check with a real mouse.
- Options > Load/Save still says "Text documents (Writer)"; Options keeps LibreOffice's page tree.
- Print is Word 2000's window (`print_layout()` in the module; `compare-print.png`): our own controls drive LibreOffice's hidden ones, everything Office lacks is behind Options... ; Excel and PowerPoint say "Print range", "Page(s)", "Slides". Collate is grey when LibreOffice greys it (depends on the printer driver). Spelling: words and extras changed, no real picture of Word 2000's window was found.
- Not tested at 2x, nor in a built image.
