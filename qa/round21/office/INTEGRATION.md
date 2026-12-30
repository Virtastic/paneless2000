# Word, Excel and PowerPoint: the last differences from Office 2000 (round 21, `office`)

What each part does and its proof: `TABLE.tsv`. Pictures: `compare-*.png` (ours beside real ones; the real ones are for comparison only, nothing of them is in a file).

## 1. Merge
`python3 -I qa/tools/merge-part.py qa/round21/office --write` (tried without `--write` on 2026-12-27, 18:33: no conflict), then `chmod 755 office/rootfs/usr/lib/paneless/office-options/boxes.py`. Or apply `patches/<part>.patch` (`patch -p1`, tried against the tree of 2026-12-27 17:45) and copy the binary files by hand:
`libpaneless-officedlg.so`, `chart.mo`, four pictures in `officedlg/rootfs/usr/share/paneless/officedlg/`, `images_office2000.zip`, `images_office2000_svg.zip` (only 12 chart pictures added to each).

| File | What |
|---|---|
| `office` extension `paneless-office`, `description.xml` | version **1.6** (or higher): without it installed profiles keep the old extension |
| `paneless_titles.py`, `pythonpath/paneless_customize.py` | commands of the new boxes; `Instead` catches LibreOffice's own ones on every way (menu, key, toolbar, right click); Customize: places in open menus, floating toolbars, 42 pictures |
| `pythonpath/paneless_boxes.py`, `paneless_word.py`, `paneless_excel.py`, `paneless_layout.py` (new) | Office's side of the boxes, one Undo step each |
| `pythonpath/paneless_options.py` | `first_thread()`: a window is only ever built in the first thread (Word died otherwise, see 3); `renewed`, `blank()` |
| `pythonpath/paneless_status.py`, `StartModule/statusbar`, `schart/statusbar` | heights, bar of the empty window and of an opened chart |
| `usr/lib/paneless/office-options/boxes.py` (new, **mode 755**), `wordboxes.py`, `excelboxes.py` (new), `window.py`, `customize.py`, `buttoneditor.py` | the windows |
| `officedlg` `paneless-officedlg.c`, `sheet-tabs.h`, `.so` | tab row, status bars, right-click menus of charts and links, `menu_letter()` (a letter in a menu opened with the mouse). Built as in `officedlg/tools/make-module.sh` |
| `office-excel` `schart/menubar`, `schart/toolbar` (new) | made by `office/tools/make-chartmenu.py` |
| `office-word` `swriter/menubar`, `StartModule/menubar` | new row Format > Tabs...; "Date and Time..." |
| `office/tools/make-xcd.py`, `paneless-office.xcd`, `paneless-word.xcd` | LibreOffice's global Alt+C taken out (it stood beside Font...); tips of the Chart toolbar; no section lines in Word |
| `theme-fixes` `recolor-assets.py` | SKIP holds our own `paneless-sheet-*.png`: the build must run this copy |

By hand: `office-excel/INTEGRATION.md`, "Not matched": the line about the height of the row of tabs no longer holds. `StartModule/menubar.xml` was changed by hand as `make-startmodule.py`
would do it; after another change of a menu run the tool. `qa/map/recount.py`: add `21/office` to `MERGED`.

## 2. After the merge
`office/tests/customize.py`, `options.py` (each: word, excel, powerpoint), `status.py`, `boxes.py` (new; Word: all boxes, Excel: Sort). One program at a time, nothing else on the screen; each first line says how.
Then an installed machine with the update: the extension must be 1.6 there and Format > Tabs... open our box.

## 3. How it works
- A box is a GTK 3 process of its own (as Tools > Options); it only sends back what was typed. Office's side reads the document, writes through LibreOffice's own properties and commands and puts all of it
  into one Undo step. Esc, Cancel and the X send nothing. If our window cannot start or the selection is one we cannot read, LibreOffice's own box opens.
- **Word died about once in three starts of a box by a command from another program** (GTK windows built in a foreign thread). A person's click always came in the first thread, so nobody could meet it.
  `first_thread()` now sends every command there: new code that opens a window must go through it.
- Font > Default... writes the user's own copy of Normal (`$(user)/paneless/Normal.ott`): a later change of ours to `Normal.ott` does not reach a user who pressed it.
- Never changed: the button ids of the save question.
- Page Setup: LibreOffice empties its Undo list when a program changes a page style. The list is locked meanwhile (`Locked`) and gets a step of ours. Not possible for "Different odd and even",
  "Different first page" and a new section in a document with headers: they make new texts inside the document; the list is empty afterwards. Borders... closes the box and opens LibreOffice's.
- Excel remembers what was chosen in Sort for a list until the program ends, as the original does.

## 4. Left over
- Still LibreOffice's layout: Word's Symbol, Borders and Shading, Columns, Style; Excel's Format Cells and Page Setup, the format boxes of a chart; every box of PowerPoint.
- No real picture found, laid out from Microsoft's descriptions or from memory: Break, Date and Time, Go To, More in Find and Replace, the second pages of Font, Paragraph and Page Setup, Sort Warning, right-click menus of charts.
- File menu: "Page Setup..." and "Recent Documents" (Word, empty window) both answer to U, so U alone only marks the line and Enter opens it. Found late, not changed.
- Greyed, nothing real behind it: TABLE.tsv. In Find: Sounds like, word forms, five special marks. Font: kerning threshold, four animations. Tabs: Bar. Insert Table: AutoFit to contents.
- A new floating toolbar lies 3 to 6 px higher than in the original picture; Word's scroll bar has no view buttons; Excel's sheet tabs are 62 px wide instead of 58.
- `sheet-tabs.h`: only seen at 2x, only Sheet1 was slanted there; repaired in this part, right at 1x and 2x.
- Not tried: Default... in Page Setup, Sort with an order of its own or merged cells, the chart boxes and menus at 2x, an update on an installed machine, a chart opened inside PowerPoint, Borders... after typing in Page Setup (what was typed is lost).
