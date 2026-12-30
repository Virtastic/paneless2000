# Round 7, apps: PDF bar and Organize Favorites, archives, Office Print and Options

## Merge
1. `patch -p1 < patches/01-ie-pdf-and-organize.patch`. New files `rootfs/usr/share/paneless/ie5/**` go to BOTH `rootfs/` and `oesweep/rootfs/` (build.sh stops if they differ).
2. `patch -p1 < patches/02-archive-manager.patch`. Binaries for `linuxapps/rootfs/`: `usr/local/lib/paneless/linuxapps/libpaneless-gtk3app.so` (built with the image's own gcc from the patched source) and `usr/share/locale/en_US/LC_MESSAGES/engrampa.mo`.
   Applies together with `scan-programs/patches/04` (both touch `linuxapps/tools/mk-ui.py`; tried in that order).
3. `rootfs/usr/share/icons/Win2K/**` (own carton drawings) into the icon theme. `mimetypes/engrampa.png` is a SYMLINK to `application-zip.png` there: replace the link, do not write through it, or .zip files change their picture too.
4. `rootfs/usr/share/glib-2.0/schemas/96_paneless-archive.gschema.override`: new file, before `glib-compile-schemas`.
5. `patch -p1 < patches/03-office-print-options.patch` and `rootfs/usr/local/lib/paneless/officedlg/libpaneless-officedlg.so` into `officedlg/rootfs/`.

No package file is replaced, so nothing needs a diversion or a recipe.
Switches back to the stock look: `PANELESS_IE_PLAIN=1`, `PANELESS_REAL_APPS=1`, `PANELESS_OFFICEDLG=0`.

## References
`refs/acroread4-toolbar-fs.gif`, `refs/acroread-pdfbar-gao.gif`, `officedlg/refs/word2000-print-csun.gif`. Side by side: `shots/compare-pdf-bar.png`, `shots/compare-office-print.png`.
No real screenshot of a Windows 2000 archive program was compared, and none of Word 2000's Options box.

## Results
Tested in a VM of final3.iso unless "harness" is written. 1x and 2x (2400x1600).

### 1. Internet Explorer
- PASS PDF bar: grey toolbar with our own drawn icons, Bookmarks/Thumbnails panel, zoom and page number at the bottom left. Harness 1x and 2x: panels, zoom, pages, rotate, hand, properties. VM 1x: Save (file identical), Print opens the Print box. VM 2x: bar, password box.
- PASS (harness) password PDF with wrong and right password; narrow window; a web page that imitates the PDF page is not restyled; with an expected element missing the stock bar stays. VM: `PANELESS_IE_PLAIN=1` = stock bar.
- PASS (harness 1x and 2x) Organize Favorites toolbar.
- NOT TESTED: drawing with the comment, highlight, text, ink, picture and signature tools; presentation mode; a PDF from a web server; adding or deleting a favourite; Organize Favorites in the VM.
- OPEN: the default page picture in Favorites is still a globe.

### 2. Archives
- PASS 1x: type names, KB sizes, dates, path column, properties, folder view, Find, About; extract (files identical); "Confirm File Replace" (No keeps, Yes replaces); add a file; password archive right and wrong; garbage .zip gives an error box; .tar.gz; stock fallback.
- PASS 2x: main window looked at; new archive from a folder made by command line, then opened.
- FAIL, stock behaviour, not changed: a cut-off .zip opens, extracts the files it still finds and says it succeeded, WITHOUT a warning.
- OPEN, stock behaviour: a wrong password leaves empty files behind; an encrypted archive can ask about the same file again after our Yes; the program hands the password to 7z on its command line itself.
- NOT TESTED: New, Add Folder, rename and delete from the window; drag and drop; dialogs at 2x.

### 3. Office
- PASS Print box laid out like Word 2000's (Printer; Page range and Copies; Print and Orientation; Zoom). What Word 2000 did not have is behind two arrows. LibreOffice's own controls are only moved, no id changed; if one is missing nothing is moved.
- PASS Word, 1x: "Print to File..." with pages 2-3 of the long test file gave a PDF with exactly these 2 pages; 2 pages per sheet plus reverse order gave 2 sheets, last pages first; preview on; both arrows; "Microsoft Word" tab.
- PASS Options box: group frames, no search field, OK before Cancel. "Printing sets document modified" was still ticked after reopening; two-digit year 1960 and middle button "No function" were found in the saved settings (these two not looked at again in the box).
- PASS Find and Replace, Paragraph open and look right; the save question still answers to N. Excel and PowerPoint: Print box opens, nothing printed from them. `PANELESS_OFFICEDLG=0` = the old Print box.
- 2x: Print and Options looked at, not operated.
- NOT POSSIBLE without a rebuild: Word 2000's tabs in Options (the tree at the left stays); "Type/Where/Comment" lines, "Current page", "Print what" and the "?" button in Print.
- NOT TESTED: a real printer, more than one copy, Collate, printing a selection, Brochure.
- With both arrows open the page gets a scroll bar. LibreOffice remembers which arrows were open.
