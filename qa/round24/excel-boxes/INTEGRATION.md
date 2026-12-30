# excel-boxes: Excel's boxes outside Format Cells and Page Setup, Chart Wizard, format boxes of a chart, Zoom box

## Files (rootfs/)
New, nobody else's:
- `office/rootfs/usr/lib/paneless/office-options/xlboxes.py` (windows), `xlfuncs.py` (Excel's categories of functions), `xlcharts.py` (Chart Wizard, Chart Type, Source Data), `xlformat.py` (Format Axis, Data Series, ...), `xladd.py` (Add Data, Add Trendline, 3-D View)
- `.../paneless-office/pythonpath/paneless_xl.py` (the work in the workbook, and the way of LibreOffice's commands to the boxes), `paneless_xlchart.py`, `paneless_xlformat.py`, `paneless_xladd.py`, `paneless_zoom.py`
- `office/tests/excel-boxes.py`

Changed, a few lines each, on the project's files of Dec 28 with Word's, ppt-format's, excel-cells', office-shared's and ppt-show's parts in them:
- `office-options/boxes.py`: five lines after `BOXES = {...}` in `main()`
- `paneless-office/paneless_titles.py`: `paneless_xl.watch()` for every workbook window; registers the Zoom box
- `pythonpath/paneless_boxes.py`: `Chart?Type`, `Chart?Source`, `Chart?Format` in `chart()`
- `office-excel/.../registry/paneless-excel.xcd`: Excel's way to write references (`Sheet2!A1`), keys F5, F3, Shift+F3, Ctrl+Shift+F3, Shift+F5, Shift+F11, Backspace, the controller of `.uno:Zoom`
- `office-excel/.../scalc/menubar/menubar.xml`: Insert > Name > Apply..., Format > Column > **W**idth (was W**i**dth). Header and Footer and Standard Width of excel-cells are kept
- `office-excel/src/gen_ui.py`: the same four labels, or the next run of the generator would take them back. The generator was behind the menu before this part
  (`menu:style="text"` of about ten entries): do not run it without bringing that up to date
- `office/tools/make-chartmenu.py` and what it writes, `office-excel/.../schart/menubar/menubar.xml` (menu of an opened chart): the two entries for error bars are gone (pages of Format Data Series now, as in Excel);
  Apply... and Header and Footer come from the worksheet's menu. The project's file was one run behind. No label changed that `libpaneless-officedlg.so` presses; no C file changed
`description.xml` is 1.7 in the project already: no change, but 1.7 is needed, or an updated machine does not register the Zoom box.

## Order
`python3 -I qa/tools/merge-part.py qa/round24/excel-boxes` (read), then with `--write`. `patches/` holds the changed files as patches, for reading.

## Where it can collide
- `boxes.py`, `paneless_titles.py`: every part registers there; keep all lines. `paneless_xl.watch()` must come after `watch(c.frame, c)`: the last one asked first, so these boxes win over the general ones of `paneless_customize.py`.
- High Contrast Black: my windows take `BLACK` from `boxes.py`, which is the scheme's text colour in today's project.
- In an opened chart LibreOffice's own commands (`.uno:FormatSelection`, `.uno:DiagramType`, `.uno:DataRanges`, `.uno:DiagramData`, `.uno:InsertMenuTrendlines`, `.uno:View3D`, `.uno:FormatAxis` and the like)
  are caught in the chart's own frame (`InChart` in `paneless_xlformat.py`), so menu, toolbar and right click open the new boxes by themselves.

## Test after merging
In a machine with a freshly started Excel at 1x and the toolbars as they come: `python3 excel-boxes.py [STEP...]`, about nine minutes in all, single steps 5 to 60 seconds, so they can be shared out:
function paste insert_delete goto find series names conditions validation filters auto subtotal seek consolidate columns protect sheets zoom keys chart form chartmenu more saved cancel.
`shared.py sheets` clicks at a fixed place: it needs the Drawing toolbar off.
On a busy computer (load over 10) single steps can fail because a box comes too late: repeat that step alone.
By eye: right click on a cell (Insert..., Delete...), on a sheet tab (Move or Copy...), double click on parts of a chart.

## On a machine that is updated
The files are replaced; Office has to be closed once. No rights, nothing to migrate. Formulas already in workbooks stay as they are, only their way of writing changes from `Sheet2.A1` to `Sheet2!A1`.

## Things to know when changing it
- An exception that goes back to LibreOffice from a listener or dispatcher of ours ends the whole program: everything in `Own`, `Clicks`, `Opened` is guarded. Keep it so.
- `GObject.add_emission_hook` must not be used in Office's process (it aborted Excel). Double click and Ctrl+1 in a chart are caught by a gesture on the workbook's window.
- `values()` that raises opens LibreOffice's own box: that is the way out for everything a box cannot read.
- LibreOffice asks before a paste over filled cells; Excel's Paste Special does not: `no_question()` switches the question off for that moment only, the user's setting stays.
- LibreOffice's own fault: protect, save, unprotect, and no chart or picture of that sheet can be chosen (also without our extension). `free()` in `paneless_xl.py` sets the view again after our Unprotect.
- Not cleared up: Excel ended twice with "Unspecified Application Error" just after the test had closed a hidden second copy of the workbook (see the report); no core file, not brought back in 30 more runs.
- Word could use the same Zoom controller; its toolbar was not mine.
