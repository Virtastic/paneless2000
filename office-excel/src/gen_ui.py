#!/usr/bin/env python3
"""Generate the Excel 2000 menubar / toolbars / statusbar for LibreOffice Calc.

Output: ../rootfs/usr/lib/libreoffice/share/config/soffice.cfg/modules/scalc/...
Spec lines: (command, label) ; "-" = separator ; (command, label, [children]) = submenu.
Labels use ~ for the mnemonic exactly as Excel 2000 underlines it.
"""
import os
from xml.sax.saxutils import quoteattr as q

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "rootfs/usr/lib/libreoffice/share/config/soffice.cfg/modules/scalc")

S = "-"
MENUS = [
 (".uno:PickList", "~File", [
   ("ment2k.office:NewDialog", "~New..."),
   (".uno:OpenFromCalc", "~Open..."),
   (".uno:CloseDoc", "~Close"),
   S,
   (".uno:Save", "~Save"),
   (".uno:SaveAs", "Save ~As..."),
   (".uno:ExportTo", "Save as Web Pa~ge..."),
   (".uno:SaveAll", "Save ~Workspace..."),
   S,
   (".uno:WebHtml", "We~b Page Preview"),
   S,
   (".uno:PageFormatDialog", "Page Set~up..."),
   (".uno:PrintRangesMenu", "Prin~t Area", [
     (".uno:DefinePrintArea", "~Set Print Area"),
     (".uno:DeletePrintArea", "~Clear Print Area"),
   ]),
   (".uno:PrintPreview", "Print Pre~view"),
   (".uno:Print", "~Print..."),
   S,
   (".uno:SendTo", "Sen~d To", [
     (".uno:SendMailDocAsMS", "~Mail Recipient (as Attachment)..."),
     (".uno:SendMail", "Mail ~Recipient..."),
   ]),
   (".uno:SetDocumentProperties", "Propert~ies"),
   S,
   (".uno:RecentFileList", "Recent Files"),
   S,
   (".uno:Quit", "E~xit"),
 ]),
 (".uno:EditMenu", "~Edit", [
   (".uno:Undo", "~Undo"),
   (".uno:Repeat", "~Repeat"),
   S,
   (".uno:Cut", "Cu~t"),
   (".uno:Copy", "~Copy"),
   (".uno:Paste", "~Paste"),
   (".uno:PasteSpecial", "Paste ~Special..."),
   (".uno:HyperlinkDialog", "Paste as ~Hyperlink"),
   S,
   (".uno:FillCellsMenu", "F~ill", [
     (".uno:FillDown", "~Down"),
     (".uno:FillRight", "~Right"),
     (".uno:FillUp", "~Up"),
     (".uno:FillLeft", "~Left"),
     (".uno:FillTable", "~Across Worksheets..."),
     (".uno:FillSeries", "~Series..."),
   ]),
   (".uno:DeleteContentsMenu", "Cle~ar", [
     (".uno:Delete", "~All"),
     (".uno:ResetAttributes", "~Formats"),
     (".uno:ClearContents", "~Contents"),
     (".uno:DeleteNote", "Co~mments"),
   ]),
   (".uno:DeleteCell", "~Delete..."),
   (".uno:Remove", "De~lete Sheet"),
   (".uno:Move", "~Move or Copy Sheet..."),
   S,
   (".uno:SearchDialog", "~Find..."),
   ("slot:5961", "R~eplace..."),
   (".uno:FocusCellAddress", "~Go To..."),
   S,
   (".uno:EditLinks", "Lin~ks..."),
   (".uno:ObjectMenue", "~Object"),
 ]),
 (".uno:ViewMenu", "~View", [
   (".uno:NormalViewMode", "~Normal"),
   (".uno:PagebreakMode", "~Page Break Preview"),
   S,
   (".uno:AvailableToolbars", "~Toolbars"),
   (".uno:InputLineVisible", "~Formula Bar"),
   (".uno:StatusBarVisible", "~Status Bar"),
   S,
   (".uno:PageFormatDialog", "~Header and Footer..."),
   (".uno:ShowAnnotations", "~Comments"),
   S,
   (".uno:FullScreen", "F~ull Screen"),
   (".uno:Zoom", "~Zoom..."),
 ]),
 (".uno:InsertMenu", "~Insert", [
   (".uno:InsertCell", "C~ells..."),
   (".uno:InsertRowsBefore", "~Rows"),
   (".uno:InsertColumnsBefore", "~Columns"),
   (".uno:Insert", "~Worksheet"),
   (".uno:InsertObjectChart", "C~hart..."),
   S,
   (".uno:InsertRowBreak", "Page ~Break"),
   (".uno:FunctionDialog", "~Function..."),
   (".uno:NamesMenu", "~Name", [
     (".uno:DefineName", "~Define..."),
     (".uno:InsertName", "~Paste..."),
     (".uno:CreateNames", "~Create..."),
     (".uno:DefineLabelRange", "~Label..."),
   ]),
   (".uno:InsertAnnotation", "Co~mment"),
   S,
   (".uno:GraphicMenu", "~Picture", [
     (".uno:Gallery", "~Clip Art..."),
     (".uno:InsertGraphic", "~From File..."),
     (".uno:BasicShapes", "~AutoShapes"),
     (".uno:FontworkGalleryFloater", "~WordArt..."),
     (".uno:TwainTransfer", "From ~Scanner or Camera..."),
   ]),
   (".uno:InsertObject", "~Object..."),
   (".uno:HyperlinkDialog", "Hyperl~ink..."),
 ]),
 (".uno:FormatMenu", "F~ormat", [
   (".uno:FormatCellDialog", "C~ells..."),
   (".uno:RowMenu", "~Row", [
     (".uno:RowHeight", "H~eight..."),
     (".uno:SetOptimalRowHeight", "~AutoFit"),
     (".uno:HideRow", "~Hide"),
     (".uno:ShowRow", "~Unhide"),
   ]),
   (".uno:ColumnMenu", "~Column", [
     (".uno:ColumnWidth", "W~idth..."),
     (".uno:SetOptimalColumnWidth", "~AutoFit Selection"),
     (".uno:HideColumn", "~Hide"),
     (".uno:ShowColumn", "~Unhide"),
   ]),
   (".uno:SheetMenu", "S~heet", [
     (".uno:RenameTable", "~Rename"),
     (".uno:Hide", "~Hide"),
     (".uno:Show", "~Unhide..."),
   ]),
   S,
   (".uno:AutoFormat", "~AutoFormat..."),
   (".uno:ConditionalFormatDialog", "Con~ditional Formatting..."),
   (".uno:DesignerDialog", "~Style..."),
 ]),
 (".uno:ToolsMenu", "~Tools", [
   (".uno:SpellDialog", "~Spelling..."),
   (".uno:AutoCorrectDlg", "~AutoCorrect..."),
   S,
   (".uno:ShareDocument", "S~hare Workbook..."),
   (".uno:ChangesMenu", "~Track Changes", [
     (".uno:TraceChangeMode", "~Highlight Changes..."),
     (".uno:AcceptChanges", "~Accept or Reject Changes..."),
   ]),
   (".uno:MergeDocuments", "Merge ~Workbooks..."),
   (".uno:ProtectMenu", "~Protection", [
     (".uno:Protect", "~Protect Sheet..."),
     (".uno:ToolProtectionDocument", "Protect ~Workbook..."),
   ]),
   S,
   (".uno:GoalSeekDialog", "~Goal Seek..."),
   (".uno:ScenarioManager", "Sc~enarios..."),
   (".uno:AuditMenu", "A~uditing", [
     (".uno:ShowPrecedents", "Trace ~Precedents"),
     (".uno:ShowDependents", "Trace ~Dependents"),
     (".uno:ShowErrors", "Trace ~Error"),
     (".uno:ClearArrows", "Remove ~All Arrows"),
   ]),
   S,
   (".uno:MacrosMenu", "~Macro", [
     (".uno:MacroDialog", "~Macros..."),
     (".uno:MacroRecorder", "~Record New Macro..."),
     S,
     (".uno:BasicIDEAppear", "~Visual Basic Editor"),
   ]),
   (".uno:ExtensionManager", "Add-~Ins..."),
   (".uno:ConfigureDialog", "~Customize..."),
   ("ment2k.office:Options", "~Options..."),
 ]),
 (".uno:DataMenu", "~Data", [
   (".uno:DataSort", "~Sort..."),
   (".uno:FilterMenu", "~Filter", [
     (".uno:DataFilterAutoFilter", "Auto~Filter"),
     (".uno:DataFilterRemoveFilter", "~Show All"),
     (".uno:DataFilterSpecialFilter", "~Advanced Filter..."),
   ]),
   (".uno:DataForm", "F~orm..."),
   (".uno:DataSubTotals", "Su~btotals..."),
   (".uno:Validation", "Va~lidation..."),
   S,
   (".uno:TableOperationDialog", "~Table..."),
   (".uno:TextToColumns", "Text to Col~umns..."),
   (".uno:DataConsolidate", "Co~nsolidate..."),
   (".uno:GroupOutlineMenu", "~Group and Outline", [
     (".uno:HideDetail", "~Hide Detail"),
     (".uno:ShowDetail", "~Show Detail"),
     S,
     (".uno:Group", "~Group..."),
     (".uno:Ungroup", "~Ungroup..."),
     S,
     (".uno:AutoOutline", "~Auto Outline"),
     (".uno:ClearOutline", "~Clear Outline"),
   ]),
   S,
   (".uno:DataDataPilotRun", "~PivotTable and PivotChart Report..."),
   S,
   (".uno:ExternalDataMenu", "Get External ~Data", [
     (".uno:ViewDataSourceBrowser", "New ~Database Query..."),
     (".uno:InsertExternalDataSource", "New ~Web Query..."),
     (".uno:InsertSheetFromFile", "Import ~Text File..."),
   ]),
   (".uno:DataAreaRefresh", "~Refresh Data"),
 ]),
 (".uno:WindowList", "~Window", [
   (".uno:NewWindow", "~New Window"),
   S,
   (".uno:SplitWindow", "~Split"),
   (".uno:FreezePanes", "~Freeze Panes"),
 ]),
 (".uno:HelpMenu", "~Help", [
   (".uno:HelpIndex", "Microsoft Excel ~Help"),
   S,
   (".uno:ExtendedHelp", "What's ~This?"),
   (".uno:Documentation", "Office on the ~Web"),
   S,
   (".uno:About", "~About Microsoft Excel"),
 ]),
]

HDR = '<?xml version="1.0" encoding="UTF-8"?>\n<!-- MENT2K: Microsoft Excel 2000 layout (generated by office-excel/src/gen_ui.py; do not edit) -->\n'


# Menu items that carry a picture in Excel 2000 (refs/excel2000-menu-*.gif); all others text-only.
ICON = {".uno:AddDirect", "ment2k.office:NewDialog", ".uno:OpenFromCalc", ".uno:Save", ".uno:ExportTo", ".uno:PrintPreview", ".uno:Print",
        ".uno:Undo", ".uno:Repeat", ".uno:Cut", ".uno:Copy", ".uno:Paste", ".uno:SearchDialog",
        ".uno:NormalViewMode", ".uno:PagebreakMode", ".uno:ShowAnnotations", ".uno:FullScreen",
        ".uno:InsertObjectChart", ".uno:FunctionDialog", ".uno:InsertAnnotation", ".uno:HyperlinkDialog",
        ".uno:FormatCellDialog", ".uno:SpellDialog", ".uno:DataSort", ".uno:DataDataPilotRun", ".uno:DataAreaRefresh",
        ".uno:HelpIndex", ".uno:ExtendedHelp", ".uno:InsertGraphic", ".uno:Gallery", ".uno:FontworkGalleryFloater",
        ".uno:BasicShapes", ".uno:SortAscending", ".uno:SortDescending", ".uno:MacroRecorder", ".uno:BasicIDEAppear",
        ".uno:ShowPrecedents", ".uno:ShowDependents", ".uno:ShowErrors", ".uno:ClearArrows", ".uno:Protect"}


def menu_xml(items, ind):
    out = []
    p = " " * ind
    for it in items:
        if it == S:
            out.append(p + "<menu:menuseparator/>")
        elif len(it) == 3:
            out.append(p + "<menu:menu menu:id=%s menu:label=%s>" % (q(it[0]), q(it[1])))
            out.append(p + " <menu:menupopup>")
            out += menu_xml(it[2], ind + 2)
            out.append(p + " </menu:menupopup>")
            out.append(p + "</menu:menu>")
        else:
            st = "" if it[0] in ICON else ' menu:style="text"'
            out.append(p + "<menu:menuitem menu:id=%s menu:label=%s%s/>" % (q(it[0]), q(it[1]), st))
    return out


def write(rel, text):
    path = os.path.join(OUT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)
    print(path)


write("menubar/menubar.xml", HDR + '<menu:menubar xmlns:menu="http://openoffice.org/2001/menu" menu:id="menubar">\n'
      + "\n".join(menu_xml(MENUS, 1)) + "\n</menu:menubar>\n")

# ---------------- toolbars ----------------
STANDARD = [
 (".uno:AddDirect", "New"), (".uno:OpenFromCalc", "Open"), (".uno:Save", "Save"), (".uno:SendMail", "E-mail"), S,
 (".uno:PrintDefault", "Print"), (".uno:PrintPreview", "Print Preview"), (".uno:SpellDialog", "Spelling"), S,
 (".uno:Cut", "Cut"), (".uno:Copy", "Copy"), (".uno:Paste", "Paste"), (".uno:FormatPaintbrush", "Format Painter"), S,
 (".uno:Undo", "Undo"), (".uno:Redo", "Redo"), S,
 (".uno:HyperlinkDialog", "Insert Hyperlink"), (".uno:AutoSum", "AutoSum"), (".uno:FunctionDialog", "Paste Function"),
 (".uno:SortAscending", "Sort Ascending"), (".uno:SortDescending", "Sort Descending"), S,
 (".uno:InsertObjectChart", "Chart Wizard"), (".uno:InsertDraw", "Drawing"), (".uno:Zoom", "Zoom"), S,
 (".uno:HelpIndex", "Microsoft Excel Help"),
]
FORMATTING = [
 (".uno:CharFontName", "Font"), (".uno:FontHeight", "Font Size"), S,
 (".uno:Bold", "Bold"), (".uno:Italic", "Italic"), (".uno:Underline", "Underline"), S,
 (".uno:AlignLeft", "Align Left"), (".uno:AlignHorizontalCenter", "Center"), (".uno:AlignRight", "Align Right"),
 (".uno:ToggleMergeCells", "Merge and Center"), S,
 (".uno:NumberFormatCurrency", "Currency Style"), (".uno:NumberFormatPercent", "Percent Style"),
 (".uno:NumberFormatThousands", "Comma Style"), (".uno:NumberFormatIncDecimals", "Increase Decimal"),
 (".uno:NumberFormatDecDecimals", "Decrease Decimal"), S,
 (".uno:DecrementIndent", "Decrease Indent"), (".uno:IncrementIndent", "Increase Indent"), S,
 (".uno:SetBorderStyle", "Borders"), (".uno:BackgroundColor", "Fill Color"), (".uno:Color", "Font Color"),
]


# Excel 2000 Font box is ~110 px and Font Size ~40 px at 96 dpi.
WIDTH = {".uno:CharFontName": ' toolbar:width="110"', ".uno:FontHeight": ' toolbar:width="40"'}


def tb_xml(items):
    out = [HDR + '<toolbar:toolbar xmlns:toolbar="http://openoffice.org/2001/toolbar" xmlns:xlink="http://www.w3.org/1999/xlink">']
    for it in items:
        if it == S:
            out.append(" <toolbar:toolbarseparator/>")
        else:
            out.append(" <toolbar:toolbaritem xlink:href=%s toolbar:text=%s%s/>" % (q(it[0]), q(it[1]), WIDTH.get(it[0], "")))
    out.append("</toolbar:toolbar>\n")
    return "\n".join(out)


write("toolbar/standardbar.xml", tb_xml(STANDARD))
write("toolbar/formatobjectbar.xml", tb_xml(FORMATTING))

# ---------------- status bar ----------------
# Excel 2000: "Ready" (mode) on the left taking the slack, then the AutoCalculate
# "Sum=" panel, then the indicator panels (CAPS / NUM / SCRL / EXT / OVR ...).
STATUS = [
 # Left, takes the slack: mode text. Stock Calc shows "Sheet n of m" here; patches/0003 turns it
 # into Excel's "Ready" / "Enter" / "Edit".
 '<statusbar:statusbaritem xlink:href=".uno:StatusDocPos" statusbar:align="left" statusbar:autosize="true" statusbar:width="120"/>',
 # AutoCalculate panel: Calc draws the selection functions ("Sum=60") in the .uno:Size item.
 '<statusbar:statusbaritem xlink:href=".uno:Size" statusbar:align="left" statusbar:ownerdraw="true" statusbar:width="130"/>',
 # Excel 2000 keyboard-indicator panels (CAPS NUM SCRL FIX OVR EXT). LibreOffice has no
 # lock-key indicators: unbound commands give empty panels of Excel's widths; OVR = Calc's
 # insert-mode item (shows "Overwrite"), EXT = selection-mode.
 '<statusbar:statusbaritem xlink:href=".uno:ment2kExcelPanelCaps" statusbar:align="center" statusbar:width="34"/>',
 '<statusbar:statusbaritem xlink:href=".uno:ment2kExcelPanelNum" statusbar:align="center" statusbar:width="34"/>',
 '<statusbar:statusbaritem xlink:href=".uno:ment2kExcelPanelScrl" statusbar:align="center" statusbar:width="34"/>',
 '<statusbar:statusbaritem xlink:href=".uno:ment2kExcelPanelFix" statusbar:align="center" statusbar:width="34"/>',
 '<statusbar:statusbaritem xlink:href=".uno:InsertMode" statusbar:align="center" statusbar:width="34"/>',
 '<statusbar:statusbaritem xlink:href=".uno:StatusSelectionMode" statusbar:align="center" statusbar:ownerdraw="true" statusbar:width="34"/>',
]
write("statusbar/statusbar.xml", HDR + '<statusbar:statusbar xmlns:statusbar="http://openoffice.org/2001/statusbar" xmlns:xlink="http://www.w3.org/1999/xlink">\n '
      + "\n ".join(STATUS) + "\n</statusbar:statusbar>\n")
