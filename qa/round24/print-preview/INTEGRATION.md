# print-preview: Print Preview of Word and Excel; none in PowerPoint

## Files (rootfs/office/...)
New, nobody else's:
- `.../paneless-office/pythonpath/paneless_preview.py`: the preview of both programs, and the PowerPoint window without a presentation
- `.../paneless-office/pythonpath/paneless_previewart.py`: Word's preview toolbar, its lists, notes and pointers, drawn by our own code
- `tests/preview.py`: the test for all three programs

Changed, a few lines each (from the project's files of Dec 28, 14:03):
- `paneless_titles.py`: "(Preview)" in the title; starts `paneless_preview`; `no_document` for the window without a document
- `pythonpath/paneless_status.py`: "Preview: Page 1 of 3" in Excel; Word's bar asks the insertion point only after it moved or the text changed.
  Before, the bar pulled the view back to the insertion point when one scrolled with the scroll bar, in the normal view too.
`patches/` holds the same two changes as patches. `description.xml` stays 1.7.

## Order
`python3 -I qa/tools/merge-part.py qa/round24/print-preview` (read), then with `--write`. Nothing else.

## Where it can collide
- `paneless_titles.py`: `excel-boxes` and `ppt-show` change it, too. In `catch()` keep every `watch(...)`; mine comes after `paneless_shared.watch`.
- No menu file and no key was changed.

## Test after merging
In a machine, as the user, with a new Office for each program (the test overwrites the open document):
`paneless-office winword --writer --norestore --accept='pipe,name=probe;urp'` (`excel --calc`, `powerpoint --impress`), then `tests/preview.py [STEP...]`.
Word and Excel about a minute each. Then `tests/status.py` and `tests/excelcells.py page header sheet`.

## On a machine that is updated
The files are replaced; Office has to be closed once. Nothing is written into LibreOffice's profile. Word keeps the buttons taken off its preview toolbar
in `office.ini`, `[preview] hidden`.

## Things to know when changing it
- Word's preview is the ordinary page view with other settings, not LibreOffice's preview: only so can one edit in it and have the rulers.
- Excel's preview is LibreOffice's own. It switches the view later than the command returns, so `when()` waits for it.
- Bars go with `destroyElement`: `hideElement` would be remembered in the profile.
- `getPosSize()` is in GTK's units, also at 2x: do not divide it by the screen's scale.
- In High Contrast Black pure black in a style sheet becomes white; hence `0x010101` in `paneless_previewart.py`.
- LibreOffice draws Excel's page about 3.5 % narrower than its zoom says.
- An exception that reaches LibreOffice ends all of Office: keep `safe` around everything it calls.

## Not found or not mine
- Excel, Ctrl+F2: opens LibreOffice's Function Wizard (as before). I found no source that says what Excel 2000 does there, so it is unchanged.
- The Help button of Excel does what Help > Microsoft Excel Help does: at the moment LibreOffice's own help in the browser.
