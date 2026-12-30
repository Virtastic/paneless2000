# office-excel/ — LibreOffice Calc as Microsoft Excel 2000

Scope: Calc module UI (menubar, Standard/Formatting toolbars, status bar) and Calc-only defaults.
Everything global (VCL look, office2000 icons, toolbar icon size, menu icons, titles "Book1 -
Microsoft Excel", accelerators, VCL DefaultFonts, sidebar/UI mode, splash, launchers) is office/'s
(see office/SHARED.md) and is not touched here.

## Merge
1. Copy `office-excel/rootfs/` over `/` in the chroot (after LibreOffice is installed and after
   office/rootfs, order does not matter — no file overlaps):
   - `/usr/lib/libreoffice/share/config/soffice.cfg/modules/scalc/menubar/menubar.xml`
   - `/usr/lib/libreoffice/share/config/soffice.cfg/modules/scalc/toolbar/standardbar.xml`
   - `/usr/lib/libreoffice/share/config/soffice.cfg/modules/scalc/toolbar/formatobjectbar.xml`
   - `/usr/lib/libreoffice/share/config/soffice.cfg/modules/scalc/statusbar/statusbar.xml`
   - `/usr/lib/libreoffice/share/registry/paneless-excel.xcd`
   - `/usr/share/paneless/excel/Book.ots` (default new-workbook template)
   These replace files owned by the `libreoffice-calc` deb, so an apt upgrade of LibreOffice
   overwrites the four XML files: updatesafe/ should divert them (`dpkg-divert --rename`) or
   re-copy them from a post-invoke hook. The .xcd and Book.ots are new files and survive.
2. Nothing to run at build or first login. Users with an existing LibreOffice profile keep their
   own toolbar layout (registrymodifications.xcu); fresh profiles get the Excel layout.
3. `src/gen_ui.py` regenerates the four XML files; `src/make_template.py` rebuilds Book.ots inside
   the image (instructions in its docstring); `src/compare.py` makes the compare images.
4. `patches/` — LibreOffice 26.2.5.2 source patches (`patch -p1 --dry-run` clean against the
   upstream tag libreoffice-26.2.5.2; NOT applied, NOT compiled — needs a LibreOffice rebuild, so
   only take them if office/ rebuilds the `libreoffice-calc` deb):
   - 0001 row/column headers: Arial 10 text (Excel uses the Normal font), raised 3D buttons
     (light top/left, shadow bottom/right), active header = bold black text, no accent fill,
     no darkened face.
   - 0002 formula bar: no fx / Sigma buttons; [X][check] appear left of "=" while editing,
     "=" always visible (Excel 2000 order).
   - 0003 status bar mode text "Ready" / "Enter" / "Edit" instead of "Sheet 1 of 3".
   - 0004 no "+" insert-sheet button next to the sheet tabs.

## What paneless-excel.xcd sets (Calc-only)
- New workbook: 3 sheets "Sheet1 Sheet2 Sheet3" (Calc/Defaults/Sheet/SheetCount=3, prefix "Sheet").
- Gridlines #C0C0C0 (Excel's automatic grid colour), cell cursor black (ColorScheme
  COLOR_SCHEME_LIBREOFFICE_AUTOMATIC: CalcCellFocus=0, CalcGrid=#C0C0C0 — Calc-only entries).
- Status bar AutoCalculate = Sum only (StatusbarFunction=9, StatusbarMultiFunction=512).
- Window state: Standard and Formatting docked on ONE row (Excel 2000 default "share one row";
  LibreOffice shows its >> overflow chevron like Excel); Drawing toolbar (View > Toolbars or the
  Drawing button) docks at the bottom like Excel; Find toolbar hidden.
- Calc factory default template (see below). Only the `ooSetupFactoryTemplateFile` key of the SpreadsheetDocument factory is set (UI name / default
  filter stay office/'s): `file:///usr/share/paneless/excel/Book.ots`.

## Book.ots (the "Book.xlt" of this install)
Default cell style Arial 10, 3 sheets, column width 8.43 (64 px = 0.6665"), row height 12.75 pt
(17 px), Excel 2000 page setup (no header/footer, margins 1" / 0.75"), automatic page-break lines
hidden (Excel only shows them after printing). Without it Calc's default column is 0.889" (85 px)
and the font box shows "Liberation Sans": LATIN_SPREADSHEET=Arial alone does not work because
Calc only takes the first *installed* font from that list.

## Requests for office/ (shared things I did not touch)
1. **Fonts — make "Arial" a real family name.** Proposed file (tested in the VM):
   `proposed-for-office/etc/fonts/conf.d/09-paneless-ms-family-names.conf` (fontconfig scan-time
   rule: Liberation Sans/Serif/Mono get "Arial"/"Times New Roman"/"Courier New" as primary family,
   Liberation name kept as second family; needs `fc-cache -f` in the chroot). Without it the font
   box shows *Arial* in italics with a yellow "font not installed" warning triangle. With it it
   reads "Arial" exactly like Excel (see shots/v4-1x.png vs v5-1x.png). Same fix serves Word
   (Times New Roman).
2. **"Exit" label.** sfx2 forces the File menu's Quit text to "E~xit %PRODUCTNAME" through a state
   update, overriding the menubar XML label, so with product name "Microsoft" it reads
   "Exit Microsoft". Patch proposed: `proposed-for-office/patches/0001-sfx2-exit-menu-label-from-menubar-xml.patch`
   (dry-run clean). Word and PowerPoint have the same issue.
3. **Menu icons.** Excel 2000 shows pictures on New, Open, Save, Print Preview, Print, Cut, Copy,
   Paste, Find, Normal, Page Break Preview, Comments, Full Screen, Chart, Function, Comment,
   Hyperlink, Cells, Spelling, Sort, PivotTable, Help, What's This. My menubar marks every other
   item `menu:style="text"`, so turning menu icons on globally gives exactly Excel's set. With menu
   icons off, GTK draws toggle commands (Print Preview, Find, Paste as Hyperlink, Split, Freeze
   Panes, Normal) with check boxes instead.
4. **Accelerators shown in menus** come from office/'s layer: Excel 2000 shows Ctrl+N (New),
   none on Save As / Print Preview / Go To (Ctrl+G), Ctrl+F/H on Find/Replace, Ctrl+1 on Cells.
5. **Icons wanted** (office2000 theme) for the toolbar commands used: .uno:AddDirect, OpenFromCalc,
   Save, SendMail, PrintDefault, PrintPreview, SpellDialog, Cut, Copy, Paste, FormatPaintbrush,
   Undo, Redo, HyperlinkDialog, AutoSum, FunctionDialog, SortAscending, SortDescending,
   InsertObjectChart, InsertDraw (Drawing), Zoom, HelpIndex; Bold, Italic, Underline, AlignLeft,
   AlignHorizontalCenter, AlignRight, ToggleMergeCells (Merge and Center), NumberFormatCurrency,
   NumberFormatPercent, NumberFormatThousands (Comma), NumberFormatIncDecimals,
   NumberFormatDecDecimals, DecrementIndent, IncrementIndent, SetBorderStyle, BackgroundColor,
   Color (Font Color).
6. **Status bar:** drawn whole since release 19, see the last section of `office/INTEGRATION.md`. After `src/gen_ui.py` put `menubar.xml` back: it has later hand edits.

## Menu mapping (Excel 2000 item -> .uno command). Omitted = no LibreOffice equivalent
File: New... (NewDoc = template dialog), Open..., Close, Save, Save As..., Save as Web Page...
(ExportTo), Save Workspace... (SaveAll), Web Page Preview (WebHtml), Page Setup..., Print Area >
Set/Clear, Print Preview, Print..., Send To > Mail Recipient (as Attachment)/Mail Recipient,
Properties, recent files (LibreOffice shows them as a "Recent Files" submenu, Excel inline), Exit.
Edit: Undo, Repeat, Cut, Copy, Paste, Paste Special..., Paste as Hyperlink (HyperlinkDialog),
Fill > Down/Right/Up/Left/Across Worksheets/Series, Clear > All (opens Delete Contents dialog)/
Formats/Contents/Comments, Delete..., Delete Sheet, Move or Copy Sheet..., Find..., Replace...
(both open Find & Replace), Go To... (focuses the Name Box), Links..., Object (LibreOffice submenu).
View: Normal, Page Break Preview, Toolbars >, Formula Bar, Status Bar, Header and Footer...
(Page Style dialog), Comments, Full Screen, Zoom...
Insert: Cells..., Rows, Columns, Worksheet (Insert Sheet dialog), Chart..., Page Break,
Function..., Name > Define/Paste/Create/Label, Comment, Picture > Clip Art (Gallery)/From File/
AutoShapes/WordArt/From Scanner, Object..., Hyperlink...
Format: Cells..., Row > Height/AutoFit/Hide/Unhide, Column > Width/AutoFit Selection/Hide/Unhide,
Sheet > Rename/Hide/Unhide, AutoFormat..., Conditional Formatting..., Style... (Styles deck).
Tools: Spelling..., AutoCorrect..., Share Workbook..., Track Changes > Highlight/Accept or Reject,
Merge Workbooks..., Protection > Protect Sheet/Protect Workbook, Goal Seek..., Scenarios...,
Auditing > Trace Precedents/Dependents/Error/Remove All Arrows, Macro > Macros.../Record New
Macro.../Visual Basic Editor (Basic IDE), Add-Ins... (Extension Manager), Customize..., Options...
Data: Sort..., Filter > AutoFilter/Show All/Advanced Filter, Form..., Subtotals..., Validation...,
Table... (Multiple Operations), Text to Columns..., Consolidate..., Group and Outline > Hide/Show
Detail, Group, Ungroup, Auto Outline, Clear Outline, PivotTable and PivotChart Report...,
Get External Data > New Database Query (data sources)/New Web Query (Link to External Data)/
Import Text File (Insert Sheet from File), Refresh Data.
Window: New Window, Split, Freeze Panes, window list. Help: Microsoft Excel Help, What's This?,
Office on the Web (Documentation), About Microsoft Excel.

**Omitted (no equivalent):** File > Send To > Routing Recipient / Exchange Folder / Online Meeting
Participant; Edit > Office Clipboard; View > Custom Views...; Insert > Name > Apply; Insert >
Picture > Organization Chart; Format > Column > Standard Width; Format > Sheet > Background;
Tools > Protection > Protect and Share Workbook; Tools > Online Collaboration; Tools > Auditing >
Show Auditing Toolbar; Tools > Macro > Security / Microsoft Script Editor; Data > Group and
Outline > Settings; Data > Get External Data > Run Saved Query / Edit Query / Data Range
Properties / Parameters; Window > Arrange... / Hide / Unhide...; Help > Show/Hide the Office
Assistant, Lotus 1-2-3 Help, Detect and Repair...

## Not matched (and why)
- Personalized (adaptive) menus/toolbars of Office 2000: LibreOffice has no equivalent; full menus
  are always shown (= Excel with "Always show full menus").
- Zoom box: Excel's "100%" combo box on the Standard toolbar has no Calc toolbar control; the
  Zoom button opens the Zoom dialog (zoom % is in the status bar context menu).
- Font / Font Size box widths are computed by LibreOffice (the `toolbar:width` hint is ignored),
  so the Formatting toolbar is wider than Excel's and overflows into the >> chevron sooner.
- Sheet tabs: Excel 2000's own since release 19 (`compare-sheettabs.png`). The four buttons beside them: `svt/ui/tabbuttons.ui`, arrows (`tools/make-tabbuttons.py
  STOCK_FILE`) and the rules at the end of `paneless-fixes.css`; the "+" sits in a box that is never shown. The slanted shapes: `officedlg/.../sheet-tabs.h`, a pass right after LibreOffice's
  own painting of the row (it reads the boundaries from LibreOffice's picture; LibreOffice paints on the event box *around* the canvas, and in a window not laid out yet there is nothing to
  read: it asks again, GTK then notes `alloc_needed` once). A double click lets the name be typed in the tab (LibreOffice's Alt+click), no "Rename Sheet" box.
  Its height is the original's since release 21. Left: the row lies below the scroll bar, tabs are 62 px wide instead of 58; coloured tabs (not in Excel 2000) keep their colour.
- Header font, raised 3D headers, header highlight, formula-bar fx/Sigma, "Ready": patches only.
- Window menu title "Untitled 1 — LibreOffice Calc" → becomes "Book1 - Microsoft Excel" with
  office/'s title hook (Excel shows "1 Book1").
- Insert > Worksheet / Edit > Clear > All open dialogs where Excel acts immediately.
- New sheets added later use LibreOffice's 0.889" default column width (compile-time constant);
  only Sheet1-3 of a new workbook have Excel's 8.43.

## QA
- VM: current ISO, live session, VNC :27, files pushed over 9p, LibreOffice profile reset before
  every run. `testcore/` is a TEST-ONLY stand-in for office/'s global defaults (small icons, no
  first-run dialog, sidebar closed, the fontconfig proposal) because office/rootfs was still empty;
  do not merge it.
- Compare images (real Excel 2000 left, PANELESS right): compare-book1-1x.png,
  compare-book1-full-1x.png, compare-toolbars-1x.png, compare-menus-1x.png (all nine menus),
  compare-statusbar-sum-1x.png, compare-book1-2x.png, compare-menu-file-2x.png,
  compare-menu-view-2x.png. References in refs/ (CSUN Excel 2000 training guide, versionmuseum).
- Screens still show LibreOffice's colibre icons and "Untitled 1 — LibreOffice Calc": those are
  office/'s (icon theme, title hook); the patches/ items are not in any screenshot (not built).
