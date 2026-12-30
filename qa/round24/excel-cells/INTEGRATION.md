# excel-cells: Format Cells, Page Setup, Style, AutoFormat, Row Height, Column Width, Standard Width

## Files (rootfs/office/...)
New, nobody else's:
- `rootfs/usr/lib/paneless/office-options/excelcells.py`: windows Format Cells (6 pages), Style, Modify, Merge Styles, AutoFormat, the three small boxes
- `rootfs/usr/lib/paneless/office-options/excelpage.py`: Page Setup (4 pages), custom Header and Footer, picking a range on the sheet
- `.../paneless-office/pythonpath/paneless_excelcells.py`: Office's side: reads the selection, writes the answer as one Undo step
- `tests/excelcells.py`: the test

Changed, a few lines each (from the project's files of Dec 28, 11:35, with the parts word and ppt-format of this round in them):
- `office-options/boxes.py`: two imports and two names in the BOXES line of `main()`. Mode stays 755.
- `paneless-office/paneless_titles.py`: the names StandardWidth and HeaderFooter (based on today's file; Standard Width greyed on a protected sheet)
- `pythonpath/paneless_customize.py`: one line `COMMANDS += ...`
- `pythonpath/paneless_word.py`: `take()` hands spreadsheets on
- `description.xml` is already 1.7 in the project: no change

## Order
1. `python3 -I qa/tools/merge-part.py qa/round24/excel-cells` (read), then with `--write`.
2. Excel's menus belong to `excel-boxes`, so they are only a patch here: `patch -p1 < qa/round24/excel-cells/patches/excel-menubar.patch`.
   View > Header and Footer opens Page Setup on that page; Format > Column gets Standard Width.
   Without it both are missing from the menu and everything else works. If `excel-boxes` changed the same places, put the two lines in by hand.
`patches/office.patch` is the same as step 1 as one patch.

## Where it can collide
- The BOXES line of `boxes.py`: other parts of this round (`office-shared`, `excel-boxes`, `ppt-show`) register their module in the same line.
  Keep every `vars(...)`.
- `office-shared` makes `BLACK` in `boxes.py` the text colour of the scheme. My windows need that in High Contrast Black:
  with today's fixed black, drawn texts and pictures are black on black there. Merge both.
- COMMANDS in `paneless_customize.py` and `take()` in `paneless_word.py`: keep all rows; `excel-boxes` may hand spreadsheets on in the same place.

## Test after merging
In a machine with a freshly started Excel (the boxes remember their last page):
`tests/excelcells.py [STEP...]`, steps: cancel number custom align font border patterns protect many page header sheet sizes standard styles auto locked.
About 4 minutes in all, 5 to 20 seconds a step. Then `tests/boxes.py`, because `paneless_word.py` and `boxes.py` changed.
By eye: High Contrast Black after `office-shared` is in.

## How to use
Ctrl+1, Format > Cells, right click > Format Cells; File > Page Setup, View > Header and Footer, the button in Print Preview;
Format > Style, AutoFormat, Row > Height, Column > Width and Standard Width, right click on a row or column header.

## On a machine that is updated
The files are replaced; Office has to be closed once to load the new extension. No settings are changed, no rights are needed, nothing to migrate.

## Things to know when changing it
- `setPrintAreas`, `setPrintTitleRows/Columns`, `setTitleRows/Columns` are recorded by LibreOffice even with a locked undo manager.
  Never set them inside the undo of our own step: Office crashes. They run in `enterUndoContext("Page Setup")` after it.
- Keep a header's content object, text, paragraph and enumerations alive while its fields are read, else LibreOffice dies.
- LibreOffice greys its AutoFormat under 3x3 cells; `Table` in `paneless_excelcells.py` has a status of its own.
