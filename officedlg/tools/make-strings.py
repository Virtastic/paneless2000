#!/usr/bin/env python3
"""Build officedlg's en_US message catalogues from LibreOffice's own UI files.
    make-strings.py SOFFICE.CFG_FOLDER            (stock share/config/soffice.cfg of the LibreOffice in the image)
Every visible text of a .ui file that names Writer/Calc/Impress or a LibreOffice-only term gets an Office 2000 wording in
program/resource/en_US/LC_MESSAGES/DOMAIN.mo; the .ui files themselves stay stock. Texts that sit in program code are in
CODE below. office/'s sfx.mo and office-ppt/'s sd.mo are merged in, so ours replace them (copy officedlg after both).
Credits, licence and About texts are left alone (SKIP)."""
import glob, os, re, subprocess, sys, tempfile
import xml.etree.ElementTree as ET
HERE = os.path.dirname(os.path.abspath(__file__)); TOP = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(HERE, "../rootfs/usr/lib/libreoffice/program/resource/en_US/LC_MESSAGES")
SKIP = {"aboutdialog.ui", "licensedialog.ui", "tipofthedaydialog.ui", "remotedialog.ui", "querysavedialog.ui"}
RULES = [
    (r"%PRODUCTNAME Writer/Web", "Web Pages"), (r"%PRODUCTNAME Writer", "Microsoft Word"),
    (r"%PRODUCTNAME Calc", "Microsoft Excel"), (r"%PRODUCTNAME Impress", "Microsoft PowerPoint"),
    (r"HTML, Calc, CSV", "HTML, OpenDocument, CSV"), (r"LibreOffice _Basic", "_Basic"), (r"Basic IDE", "Visual Basic Editor"),
    (r"by Writer/Web", "by Word"), (r"\bWriter/Web\b", "Web page"), (r"\bWriter\b", "Word"), (r"(?<!_)\bImpress\b(?! Remote)", "PowerPoint"),
    (r"(?<!Open)(?<!Star)(?<!Star_)(?<!_)\bCalc\b", "Excel"),
]
EXACT = {   # whole texts
    "%PRODUCTNAME %PRODUCTVERSION Document Recovery": "%PRODUCTNAME Document Recovery",
    "ODF Cryptography": "Encryption and Signatures",
    "OpenPGP encryption _key:": "Encryption _key:",
    "Default File Format and ODF Settings": "Default File Format",
    "ODF format version:": "OpenDocument version:",
    "Warn when not saving in ODF or default format": "Warn when not saving in OpenDocument or default format",
    "Not using ODF 1.4 Extended may cause information to be lost.": "Not using version 1.4 Extended may cause information to be lost.",
    "ODF spreadsheet (not saved by %PRODUCTNAME):": "OpenDocument spreadsheet (not saved by %PRODUCTNAME):",
    "Hybrid PDF (em_bed ODF file)": "Hybrid PDF (em_bed OpenDocument file)",
}
# "Calc A1" and "Excel A1" are two different formula syntaxes: both names stay
KEEP = re.compile(r"^(_?Calc|Calc A1.*|_?Impress Presentation|.*StarCalc.*|.*Star_Calc.*|.*Microsoft (Office|Word|PowerPoint).*)$", re.S)
CODE = {    # texts in program code: domain -> [(context, stock text, ours)]
    "cui": [("spellingdialog|" + c, t, n) for c, t, n in (      # Word 2000's words
        ("notindictft", "_Not in Dictionary", "Not in Dictionar_y:"), ("suggestionsft", "_Suggestions", "Suggestio_ns:"),
        ("ignore", "_Ignore Once", "_Ignore"), ("ignoreall", "I_gnore All", "I_gnore All"), ("add", "Add to _Dictionary", "_Add"),
        ("addmb", "Add to _Dictionary", "_Add"), ("change", "Co_rrect", "_Change"), ("changeall", "Correct A_ll", "Change A_ll"),
        ("autocorrect", "Add to _AutoCorrect", "AutoCo_rrect"))] + [
        ("SID_SW_EDITOPTIONS_RES", "%PRODUCTNAME Writer", "Microsoft Word"),
        ("SID_SW_ONLINEOPTIONS_RES", "%PRODUCTNAME Writer/Web", "Web Pages"),
        ("SID_SC_EDITOPTIONS_RES", "%PRODUCTNAME Calc", "Microsoft Excel"),
        ("SID_SD_EDITOPTIONS_RES", "%PRODUCTNAME Impress", "Microsoft PowerPoint"),
        ("SID_SM_EDITOPTIONS_RES", "%PRODUCTNAME Math", "Microsoft Equation"),
        ("SID_SB_STARBASEOPTIONS_RES", "%PRODUCTNAME Base", "Databases"),
        ("SID_GENERAL_OPTIONS_RES", "Basic IDE", "Visual Basic Editor"),
        ("RID_SVXSTR_CHG_MATH", "MathType to %PRODUCTNAME Math or reverse", "MathType to equation or reverse"),
        ("RID_SVXSTR_CHG_WRITER", "WinWord to %PRODUCTNAME Writer or reverse", "Embedded Word documents"),
        ("RID_SVXSTR_CHG_CALC", "Excel to %PRODUCTNAME Calc or reverse", "Embedded Excel worksheets"),
        ("RID_SVXSTR_CHG_IMPRESS", "PowerPoint to %PRODUCTNAME Impress or reverse", "Embedded PowerPoint presentations"),
    ],
    "chart": [      # Excel 2000's names of the parts of a chart (Chart toolbar, tooltips) and its status bar
        ("datarangedialog|DataRangeDialog", "Data Ranges", "Source Data"), ("3dviewdialog|3DViewDialog", "3D View", "3-D View"),
        ("STR_OBJECT_DIAGRAM", "Chart", "Plot Area"),
        ("STR_OBJECT_DIAGRAM_WALL", "Chart Wall", "Plot Area"), ("STR_OBJECT_DIAGRAM_FLOOR", "Chart Floor", "Floor"),
        ("STR_OBJECT_TITLE_MAIN", "Main Title", "Chart Title"),
        ("STR_OBJECT_TITLE_X_AXIS", "X Axis Title", "Category Axis Title"), ("STR_OBJECT_TITLE_Y_AXIS", "Y Axis Title", "Value Axis Title"),
        ("STR_OBJECT_TITLE_SECONDARY_X_AXIS", "Secondary X Axis Title", "Secondary Category Axis Title"),
        ("STR_OBJECT_TITLE_SECONDARY_Y_AXIS", "Secondary Y Axis Title", "Secondary Value Axis Title"),
        ("STR_OBJECT_AXIS_X", "X Axis", "Category Axis"), ("STR_OBJECT_AXIS_Y", "Y Axis", "Value Axis"),
        ("STR_OBJECT_SECONDARY_X_AXIS", "Secondary X Axis", "Secondary Category Axis"),
        ("STR_OBJECT_SECONDARY_Y_AXIS", "Secondary Y Axis", "Secondary Value Axis"),
        ("STR_OBJECT_GRID_MAJOR_X", "X Axis Major Grid", "Category Axis Major Gridlines"),
        ("STR_OBJECT_GRID_MAJOR_Y", "Y Axis Major Grid", "Value Axis Major Gridlines"),
        ("STR_OBJECT_GRID_MAJOR_Z", "Z Axis Major Grid", "Z Axis Major Gridlines"),
        ("STR_OBJECT_GRID_MINOR_X", "X Axis Minor Grid", "Category Axis Minor Gridlines"),
        ("STR_OBJECT_GRID_MINOR_Y", "Y Axis Minor Grid", "Value Axis Minor Gridlines"),
        ("STR_OBJECT_GRID_MINOR_Z", "Z Axis Minor Grid", "Z Axis Minor Gridlines"),
        ("STR_TIP_DATASERIES", "Data Series '%SERIESNAME'", 'Series "%SERIESNAME"'),
        ("STR_OBJECT_FOR_SERIES", "%OBJECTNAME for Data Series '%SERIESNAME'", 'Series "%SERIESNAME" %OBJECTNAME'),
        ("STR_TIP_DATAPOINT", "Data Point %POINTNUMBER, data series %SERIESNUMBER, values: %POINTVALUES", 'Series "%SERIESNAME" Point %POINTNUMBER, %POINTVALUES'),
        ("STR_STATUS_DATAPOINT_MARKED", "Data point %POINTNUMBER in data series %SERIESNUMBER selected, values: %POINTVALUES", "Ready"),
        ("STR_STATUS_OBJECT_MARKED", "Selection: %OBJECTNAME", "Ready"),
    ],
    "svx": [
        ("RID_SVXSTR_SEARCH_NOT_FOUND", "Search key not found", "The search item was not found."),
        ("RID_SVXSTR_SEARCH_END", "Reached the end of the document", "The end of the document has been reached."),
        ("RID_SVXSTR_SEARCH_START", "Reached the beginning of the document", "The beginning of the document has been reached."),
        ("RID_SVXSTR_SEARCH_END_SHEET", "Reached the end of the sheet", "The end of the sheet has been reached."),
        ("RID_SVXSTR_SEARCH_END_WRAPPED", "Reached the end of the document, continued from the beginning",
         "The end of the document has been reached. The search continued at the beginning."),
        ("RID_SVXSTR_SEARCH_START_WRAPPED", "Reached the beginning of the document, continued from the end",
         "The beginning of the document has been reached. The search continued at the end."),
    ],
    "sw": [
        ("STR_POOLCOLL_STANDARD", "Default Paragraph Style", "Normal"),             # Word's files know the default style as Normal: no second style of that name needed
        ("STR_PRINTOPTUI_PRODUCTNAME", "%PRODUCTNAME %s", "Microsoft Word"),        # tab of the Print box
        ("STR_PRINTOPTUI_PRINTALLPAGES", "~All Pages", "~All"),
        ("RES_SRCTYPES", "%PRODUCTNAME Calc", "OpenDocument Spreadsheet"),
        ("RES_SRCTYPES", "%PRODUCTNAME Draw/%PRODUCTNAME Impress", "OpenDocument Drawing or Presentation"),
        ("STR_SPELLING_COMPLETED", "The spellcheck is complete.", "The spelling check is complete."),
        ("RID_SW_ERRHDL", "Internal error in %PRODUCTNAME Writer file format.", "Internal error in the OpenDocument Text file format."),
    ],
    "sd": [("STR_IMPRESS_PRINT_UI_GROUP_NAME", "%PRODUCTNAME %s", "Microsoft PowerPoint"),
        ("STR_END_SPELLING", "Spellcheck of entire document has been completed.", "The spelling check is complete."),
        ("STR_END_SPELLING_OBJ", "The spellcheck for the selected objects has been completed.", "The spelling check is complete.")] + [
        (c, "%PRODUCTNAME Impress " + t, "Microsoft PowerPoint " + t) for c, t in (
            ("STR_SAR_WRAP_FORWARD", "has searched to the end of the presentation. Do you want to continue at the beginning?"),
            ("STR_SAR_WRAP_BACKWARD", "has searched to the beginning of the presentation. Do you want to continue at the end?"),
            ("STR_ANNOTATION_WRAP_FORWARD", "reached the end of the presentation. Do you want to continue at the beginning?"),
            ("STR_ANNOTATION_WRAP_BACKWARD", "reached the beginning of the presentation. Do you want to continue at the end?"))],
    "vcl": [        # Print box, wording of refs/word2000-print-csun.gif
        ("printdialog|print", "_Print", "OK"), ("printdialog|rbAllPages", "_All pages", "_All"),
        ("printdialog|setup", "Properties...", "Properties"), ("printdialog|collate", "_Collate", "Colla_te"),
        ("printdialog|label2", "Range and Copies", "Page range and copies"),
        ("printdialog|liststore3", "Odd and Even Pages", "All pages in range"), ("printdialog|liststore3", "Odd Pages", "Odd pages"),
        ("printdialog|liststore3", "Even Pages", "Even pages"),
    ],
    "svt": [
        ("STR_DESCRIPTION_OO_WRITER_DOC", "%PRODUCTNAME Writer Document", "OpenDocument Text"),
        ("STR_DESCRIPTION_OO_CALC_DOC", "%PRODUCTNAME Calc Spreadsheet", "OpenDocument Spreadsheet"),
        ("STR_DESCRIPTION_OO_IMPRESS_DOC", "%PRODUCTNAME Impress Presentation", "OpenDocument Presentation"),
    ],
    "fps": [("STR_FILEDLG_SAVE", "Save", "Save As")],
    "sc": [
        ("SCSTR_PRINTOPT_PRINTALLPAGES", "All ~Pages", "~All"),
        ("SCSTR_PRINTOPT_ALLSHEETS", "Print All Sheets", "Entire workbook"),     # words of Excel 2000's "Print what" group
        ("SCSTR_PRINTOPT_SELECTEDSHEETS", "Print Selected Sheets", "Active sheet(s)"),
        ("SCSTR_PRINTOPT_SELECTEDCELLS", "Print Selected Cells", "Selection"),
        ("SCSTR_PRINTOPT_PRODNAME", "%PRODUCTNAME %s", "Microsoft Excel"),
        ("STR_SPELLING_STOP_OK", "The spellcheck of this sheet has been completed.", "The spelling check is complete for the entire sheet."),
        ("STR_SPELLING_BEGIN_TAB", "Should the spellcheck be continued at the beginning of the current sheet?", "Do you want to continue checking at the beginning of the sheet?"),
        ("STR_MSSG_DOSUBTOTALS_0", "%PRODUCTNAME Calc", "Microsoft Excel"),
    ],
}
def esc(s): return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
def main(cfg):
    want = {}
    for d, l in CODE.items():
        for c, s, o in l:
            want.setdefault(d, {})[(c, s)] = o
    for f in sorted(glob.glob(cfg + "/**/*.ui", recursive=True)):
        if os.path.basename(f) in SKIP or "notebookbar" in f: continue
        r = ET.parse(f).getroot(); dom = r.get("domain")
        for e in r.iter():
            t, c = e.text, e.get("context")
            if e.get("translatable") != "yes" or not t or not c or not dom: continue
            n = EXACT.get(t)
            if n is None:
                if KEEP.match(t): continue
                n = t
                for a, b in RULES: n = re.sub(a, b, n)
            if n != t: want.setdefault(dom, {})[(c, t)] = n
    os.makedirs(OUT, exist_ok=True); tmp = tempfile.mkdtemp(); tot = 0
    for dom, m in sorted(want.items()):
        po = os.path.join(tmp, dom + ".po")
        with open(po, "w") as o:
            o.write('msgid ""\nmsgstr ""\n"Content-Type: text/plain; charset=UTF-8\\n"\n"Language: en_US\\n"\n')
            for (c, s), n in sorted(m.items()): o.write("\nmsgctxt %s\nmsgid %s\nmsgstr %s\n" % (esc(c), esc(s), esc(n)))
        src = [po]
        for w in ("office", "office-ppt"):
            q = os.path.join(TOP, w, "rootfs/usr/lib/libreoffice/program/resource/en_US/LC_MESSAGES", dom + ".mo")
            if os.path.exists(q):
                subprocess.run(["msgunfmt", "-o", po + "." + w, q], check=True); src.insert(0, po + "." + w)
        subprocess.run(["msgcat", "--use-first", "-o", po + ".all"] + src, check=True)
        subprocess.run(["msgfmt", "-o", os.path.join(OUT, dom + ".mo"), po + ".all"], check=True)
        print("%-10s %3d texts%s" % (dom, len(m), "  + " + ", ".join(s.rsplit(".", 1)[1] for s in src[:-1]) if len(src) > 1 else "")); tot += len(m)
        if os.environ.get("SHOW"):
            for (c, s), n in sorted(m.items()): print("   ", repr(s[:110]), "->", repr(n[:110]))
    print(tot, "texts")
main(sys.argv[1])
