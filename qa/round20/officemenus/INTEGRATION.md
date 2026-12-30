# Right-click menus of Word, Excel and PowerPoint

## What to merge
1. `rootfs/office-word/rootfs/`, `rootfs/office-excel/rootfs/`, `rootfs/office-ppt/rootfs/` into the packages of the same name. All files are new in the tree
   (LibreOffice's own `popupmenu/*.xml` of swriter, scalc, simpress; Word's `swriter/ui/spellmenu.ui`; `editeng/ui/spellmenu.ui` for the text of all three).
2. Pictures: `python3 qa/round20/officemenus/tools/add-icon-links.py .../images_office2000.zip .../images_office2000_svg.zip` (both zips of `office/`).
   Three lines in links.txt, no new picture: lists' Increase/Decrease Indent and Edit Comment. **Without it these three entries fall back to another picture or none.**
   `patches/icons-build.py.patch` puts the same lines into `office/tools/icons/build.py`, so a rebuild keeps them.
3. `tools/` and `stock/` to `office/tools/popupmenus/` or similar: the XML files are written by `make-popups.py`, the two .ui by `make-spellmenus.py`; change the tables there, not the XML.
   `python3 make-popups.py OUT images_office2000.zip stock` / `python3 make-spellmenus.py stock/swriter-spellmenu.ui stock/editeng-spellmenu.ui OUT`

## chroot-setup.sh
Nothing must be added: the three `cp -a` lines take the files along and `paneless-reapply --build` diverts replaced package files (`FILE.distrib`), as with Excel's and PowerPoint's menu bars.
That was read in the scripts, not run: after the build check `dpkg-divert --list | grep -c popupmenu` (expected 59) and `grep spellmenu` (2).
Do not name these files in Word's own divert loop as well: one file must have one diversion. Installed machines: the ordinary `update/make-update` package.

## How the menus work
- LibreOffice leaves out what is not possible at that place (also separators and submenus that become empty), so one file serves several of Office's menus: `text.xml` is plain text, list, link, field and note.
- An entry has a picture only if our own zip has it; `make-popups.py` checks that. A submenu must not hold separators, otherwise it stays when it is empty.
- `oleobject.xml` ends with a separator on purpose: the program adds the object's own "Edit" there.
- Do not add `Edit Points` to AutoShape or line menus: tried, the command does nothing there.

## Tested
In a machine of my own, 1x and 2x, with today's gtk.css, officedlg module and svg zip. What was pressed is in TABLE.tsv. No menu was empty.
Shift+F10 and the menu key were tried in Word (text) and the menu key in PowerPoint's outline: same menu as by mouse. Not tried in Excel.

## Not possible with these files (needs code)
**Done by the main session on 2026-12-27 in `officedlg/`: grey Cut/Copy/indent, five bold suggestions, toolbars and menu bar. AutoFit corrected everywhere.**
- Cut/Copy grey instead of missing when nothing is selected; the same for the second indent command in a list.
- On a link both "Hyperlink..." and the submenu "Hyperlink" are shown (Office: the submenu only). Synonyms also shows in lists (Word 2000: not).
- "Ignore" and up to 8 suggestions, not bold (Word 2000: 5, bold); "Word is.../Paragraph is English" at the end in Excel/PowerPoint text.
- Right click on a toolbar shows LibreOffice's own menu (hidden buttons, Visible Buttons, Customize Toolbar...), on an empty toolbar place, the menu bar and Word's status bar none. Office: list of toolbars + Customize...
- Inside an opened chart LibreOffice builds the menu itself ("Data Ranges...", two pictures that are not ours). Excel's status bar menu was right already.
All could go through one XContextMenuInterceptor / the officedlg module except chart and toolbar; not built, both are outside this folder.

## Found on the way (not changed)
- Word's menu bar, Table > AutoFit > AutoFit to Contents uses `.uno:SetOptimalColumnWidth`: it only spreads the width (no change with equal contents). `.uno:SetMinimalColumnWidth` really shrinks columns to their contents (tried).
  I kept the menu bar's command so both are the same; better change both.
- Once "Program Error" stood there after I ended Word by kill shortly after Edit Picture; not seen again in a second run without Edit Picture.
- Font boxes of the toolbars show GTK's own edit menu with "Insert Emoji".
