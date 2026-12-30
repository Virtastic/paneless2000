#!/usr/bin/env python3
"""Generate office/rootfs/usr/lib/libreoffice/share/registry/paneless-office.xcd
(system-wide LibreOffice defaults for PANELESS: Office 2000 look and behaviour)."""
import os, sys
from xml.sax.saxutils import escape

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rootfs/usr/lib/libreoffice/share/registry/paneless-office.xcd")

def prop(name, typ, val, loc=False):
    if isinstance(val, bool):
        val = "true" if val else "false"
    lang = ' xml:lang="en-US"' if loc else ""
    return f'<prop oor:name="{name}"><value{lang}>{escape(str(val))}</value></prop>'

parts = []
def comp(pkg, name, body):
    parts.append(f'<oor:component-data oor:package="{pkg}" oor:name="{name}">{body}</oor:component-data>')

def node(name, body, op=None):
    o = f' oor:op="{op}"' if op else ""
    return f'<node oor:name="{escape(name)}"{o}>{body}</node>'

FAR = 4102444800  # 2100-01-01: donate / get-involved infobars never "due"

# --- product name, What's New, donate ---
comp("org.openoffice", "Setup",
     node("Product",
          prop("ooName", "s", "Microsoft Office") +
          prop("WhatsNew", "b", False) +
          prop("LastTimeDonateShown", "l", FAR) +
          prop("LastTimeGetInvolvedShown", "l", FAR)) +
     node("Office", node("Factories",
          node("com.sun.star.text.TextDocument",
               prop("ooSetupFactoryUIName", "s", "Word") +
               prop("ooSetupFactoryDefaultFilter", "s", "MS Word 97")) +
          node("com.sun.star.sheet.SpreadsheetDocument",
               prop("ooSetupFactoryUIName", "s", "Excel") +
               prop("ooSetupFactoryDefaultFilter", "s", "MS Excel 97")) +
          node("com.sun.star.presentation.PresentationDocument",
               prop("ooSetupFactoryUIName", "s", "PowerPoint") +
               prop("ooSetupFactoryDefaultFilter", "s", "MS PowerPoint 97")))))

# --- Common: icons, tips, crash report, alien format nag, help popup ---
comp("org.openoffice.Office", "Common",
     node("Misc",
          prop("SymbolStyle", "s", "office2000_svg") +
          prop("SymbolSet", "h", 0) +            # small (16x16) toolbar icons
          prop("SidebarIconSize", "h", 1) +      # ToolBoxButtonSize::Small
          prop("NotebookbarIconSize", "h", 1) +
          prop("ShowTipOfTheDay", "b", False) +
          prop("CrashReport", "b", False) +
          prop("ShowDonation", "b", False) +
          prop("PerformFileExtCheck", "b", False) +
          prop("QuerySetInsMode", "b", False) +         # the Insert key switches to overtyping without a question
          prop("QueryShowFieldName", "b", False) +      # Alt+F9 likewise
          prop("ShowLinkWarningDialog", "b", False) +   # Insert > Picture > Link to File likewise
          prop("UseSystemFileDialog", "b", True)) +
     node("Save", node("Document", prop("WarnAlienFormat", "b", False))) +
     node("Help", prop("BuiltInHelpNotInstalledPopUp", "b", False) +
          prop("HelpRootURL", "s", "ms-its:office.htm?")) +
     node("History", prop("PickListSize", "i", 4)) +     # Tools > Options > Recently used file list: 4 entries
     # pictures in menus (each app's menubar marks the items Office shows as text-only)
     node("View", node("Menu", prop("ShowIconsInMenues", "b", True) + prop("IsSystemIconsInMenus", "b", False))))

# --- no infobars Office 2000 never had ---
comp("org.openoffice.Office.UI", "Infobar",
     node("Enabled",
          prop("Donate", "b", False) + prop("GetInvolved", "b", False) +
          prop("WhatsNew", "b", False) + prop("HyphenationMissing", "b", False)))

# --- classic menus + toolbars (no notebookbar) ---
tm = "".join(node(app, prop("Active", "s", "Default")) for app in ("Writer", "Calc", "Impress", "Draw"))
comp("org.openoffice.Office.UI", "ToolbarMode", node("Applications", tm))

# --- no online update check ---
comp("org.openoffice.Office", "Jobs",
     node("Jobs", node("UpdateCheck", node("Arguments",
          prop("AutoCheckEnabled", "b", False) + prop("AutoDownloadEnabled", "b", False)))))

# --- Office 2000 default fonts (Liberation = metric clones via fontconfig aliases) ---
SANS = "Arial;Liberation Sans;Arimo;DejaVu Sans;Tahoma"
SERIF = "Times New Roman;Liberation Serif;Tinos;DejaVu Serif"
MONO = "Courier New;Liberation Mono;Cousine;DejaVu Sans Mono"
def fprop(n, v):
    return f'<prop oor:name="{n}" oor:type="xs:string" oor:op="replace"><value>{escape(v)}</value></prop>'
fonts = (fprop("LATIN_SPREADSHEET", SANS) + fprop("LATIN_TEXT", SERIF) +
         fprop("LATIN_PRESENTATION", SERIF) + fprop("LATIN_HEADING", SANS) +
         fprop("LATIN_FIXED", MONO))
comp("org.openoffice", "VCL", node("DefaultFonts", node("en", fonts)))

# Word 2000 Normal.dot: Times New Roman 12; headings Arial. Heights are 1/100 mm.
comp("org.openoffice.Office", "Writer",
     node("Revision", node("LinesChanged", prop("Color", "i", -1))) +       # Track Changes: "Auto", as in Word
     node("DefaultFont",
          prop("Standard", "s", "Times New Roman") + prop("StandardHeight", "i", 423) +
          prop("Heading", "s", "Arial") + prop("HeadingHeight", "i", 494) +
          prop("List", "s", "Times New Roman") + prop("ListHeight", "i", 423) +
          prop("Caption", "s", "Times New Roman") + prop("CaptionHeight", "i", 353) +
          prop("Index", "s", "Times New Roman") + prop("IndexHeight", "i", 423)))

# --- Microsoft Office 2000 keyboard shortcuts (per module, on top of LibreOffice's) ---
# A menu shows the module's key for its command, else the global one; with two keys for one
# command it picks either. So every command shown in an Office menu keeps exactly one key, and
# extra keys go to the same function through its "slot:" number (menus never look those up):
# slot:5501 Open, 5502 Save As, 5505 Save, 5311 Paste Special (no key in any Office 2000
# menu), 5961 Find & Replace (the Replace... item). Calc-only commands keep their key through
# an argument the command ignores (".uno:X?PanelessKey:bool=true"), as F5 Go To does in Writer.
ACC = {
    "com.sun.star.text.TextDocument": {
        "F_MOD1": ".uno:SearchDialog", "H_MOD1": "slot:5961",
        "G_MOD1": ".uno:GotoPage", "F5": ".uno:GotoPage?PanelessKey:bool=true",
        "F7": ".uno:SpellingAndGrammarDialog", "F2_MOD1": ".uno:PrintPreview",    # stock: Fields
        "F12": "slot:5502", "F12_SHIFT": "slot:5505", "F12_MOD1": "slot:5501",
        "F4": ".uno:Repeat", "D_MOD1": ".uno:FontDialog?PanelessKey:bool=true",
        "1_MOD1": ".uno:SpacePara1", "2_MOD1": ".uno:SpacePara2", "5_MOD1": ".uno:SpacePara15",
        "M_MOD1": ".uno:IncrementIndent", "M_SHIFT_MOD1": ".uno:DecrementIndent",
        "SPACE_MOD1": ".uno:ResetAttributes", "Q_MOD1": ".uno:SetDefault",
        "L_SHIFT_MOD1": ".uno:DefaultBullet", "V_SHIFT_MOD1": "slot:5311",
        "F1_SHIFT": None,
        # keys Word 2000 does not show next to Go To, Page Setup, Ruler, Full Screen, Style
        "F5_SHIFT_MOD1": None, "P_SHIFT_MOD2": None, "R_SHIFT_MOD1": None,
        "J_SHIFT_MOD1": None, "F11": None,
        # Tools > Macro: Macros... Alt+F8, Visual Basic Editor Alt+F11 (stock: Alt+F11 = Macros)
        "F8_MOD2": ".uno:MacroDialog", "F11_MOD2": ".uno:BasicIDEAppear",
    },
    "com.sun.star.sheet.SpreadsheetDocument": {
        "F_MOD1": ".uno:SearchDialog", "H_MOD1": "slot:5961",
        "G_MOD1": ".uno:FocusCellAddress", "T_SHIFT_MOD1": None,
        "F7": ".uno:SpellDialog", "F11": ".uno:InsertObjectChart",
        "F12": "slot:5502", "F12_SHIFT": "slot:5505", "F12_MOD1": "slot:5501",
        "R_MOD1": ".uno:FillRight", "9_MOD1": ".uno:HideRow", "0_MOD1": ".uno:HideColumn",
        "F1_SHIFT": None, "J_SHIFT_MOD1": None,
        "V_SHIFT_MOD1": "slot:5311", "SUBTRACT_MOD1": ".uno:DeleteCell?PanelessKey:bool=true",
        "F8_MOD2": ".uno:MacroDialog", "F11_MOD2": ".uno:BasicIDEAppear",
    },
    "com.sun.star.presentation.PresentationDocument": {
        "F_MOD1": ".uno:SearchDialog", "H_MOD1": "slot:5961",
        "F7": ".uno:SpellDialog", "F12": "slot:5502", "F12_SHIFT": "slot:5505",
        "F12_MOD1": "slot:5501", "M_MOD1": ".uno:InsertPage",      # not InsertSlide: that is only a menu name for it, a key with it did nothing
        "D_MOD1": ".uno:CopyObjects",
        "F1_SHIFT": None, "V_SHIFT_MOD1": "slot:5311",
        "N_SHIFT_MOD1": None, "O_SHIFT_MOD1": None, "Q_MOD1": None, "F11": None,
        "R_SHIFT_MOD1": None, "F3_SHIFT": None,
        "F8_MOD2": ".uno:RunMacro", "F11_MOD2": ".uno:BasicIDEAppear",   # PowerPoint's Macros... = RunMacro
    },
}
# the window without a document: Ctrl+N means the program that was open last (extensions/paneless-office)
for d in ACC.values():                                         # the menu shows Ctrl+N beside New...; pressed, it opens a blank document (paneless_titles.py)
    d["N_MOD1"] = "paneless.office:NewDialog"
ACC["com.sun.star.frame.StartModule"] = dict(ACC["com.sun.star.text.TextDocument"], N_SHIFT_MOD1=None,
                                             O_SHIFT_MOD1=None, Q_MOD1=None, Y_SHIFT_MOD1=None)
# global keys Office 2000 does not have or show (Save As, New..., Print Preview, Exit); Shift+F1: LibreOffice's What's This carries the clicked command out (Print prints)
GLOBAL_REMOVE = ["F1_SHIFT", "S_SHIFT_MOD1", "N_SHIFT_MOD1", "O_SHIFT_MOD1", "Q_MOD1", "C_MOD2"]         # Alt+C: LibreOffice's own for Font

def keys(d):
    return "".join(f'<node oor:name="{k}" oor:op="remove"/>' if c is None
                   else node(k, prop("Command", "s", c, loc=True), op="replace") for k, c in d.items())
mods = "".join(node(mod, keys(d)) for mod, d in ACC.items())
glob = keys({k: None for k in GLOBAL_REMOVE})
comp("org.openoffice.Office", "Accelerators",
     node("PrimaryKeys", node("Global", glob) + node("Modules", mods)))

# --- round 2: Office 2000 window furniture ---
# no sidebar (not even its tab strip): generic id and every module that ships its own default
comp("org.openoffice.Office", "Views",
     node("Windows", "".join(node(w, '<prop oor:name="Visible" oor:type="xs:boolean"><value>false</value></prop>', op="replace")
                             for w in ("10336", "swriter/10336", "scalc/10336", "simpress/10336", "sdraw/10336"))))
# toolbars not locked, so each shows its grip like Office 2000
comp("org.openoffice.Office.UI", "GlobalSettings",
     node("Toolbars", node("States", prop("Locked", "b", False))))
# dark grey (#808080, Win2K "Application Background") around the page; black page edge + shadow
# (the shape comes from sw/res/page-shadow-mask in the office2000 icon themes)
comp("org.openoffice.Office", "UI",
     node("ColorScheme", node("ColorSchemes", node("COLOR_SCHEME_LIBREOFFICE_AUTOMATIC",
          node("AppBackground", prop("Color", "i", 0x808080)) +
          node("Shadow", prop("IsVisible", "b", True) + prop("Color", "i", 0)), op="fuse"))))
# New, Open and Save toolbar buttons without LibreOffice's drop-down arrows (document types,
# recent files, Save As). Menus keep their controllers: per-app menus use .uno:NewDoc for New...
# (never private:factory/..., which replaces the document in the same window).
comp("org.openoffice.Office.UI", "Controller",
     node("Registered",
          node("ToolBar", "".join(f'<node oor:name="{n}" oor:op="remove"/>' for n in (
              "org.apache.openoffice.comp.framework.NewToolbarController",   # New: no doc-type arrow
              "OpenToolbarController", "WriterOpenToolbarController",        # Open: no recent-files arrow
              "CalcOpenToolbarController", "SaveToolbarController"))) +       # Save: no Save As arrow
          node("StatusBar", node("org.paneless.office.Status",                   # the whole bar is one item: pythonpath/paneless_status.py
               prop("Command", "s", ".uno:PanelessStatus") + prop("Module", "s", "") + prop("Controller", "s", "org.paneless.office.Status"), op="replace"))))
# Menu pictures: LibreOffice looks a picture up only for commands with the image flag
# (Properties bit 1). Stock .uno:SendMailDocAsMS (Word/Excel File > Send To > Mail Recipient)
# has none, so our envelope would never show.
for cmds in ("GenericCommands", "WriterCommands", "CalcCommands", "DrawImpressCommands"):
    comp("org.openoffice.Office.UI", cmds, node("UserInterface", node("Commands",
         node(".uno:SendMailDocAsMS", prop("Properties", "i", 1)))))

# Excel 2000's Chart toolbar: its words, and the picture flag that the stock Data Table command lacks
comp("org.openoffice.Office.UI", "ChartCommands", node("UserInterface", node("Commands", "".join(
     node(".uno:" + c, prop("TooltipLabel", "s", tip, loc=True) + prop("Properties", "i", 1)) for c, tip in (
         ("FormatSelection", "Format Selected Object"), ("DiagramType", "Chart Type"), ("ToggleLegend", "Legend"), ("InsertMenuDataTable", "Data Table"),
         ("DataInRows", "By Row"), ("DataInColumns", "By Column"))))))
comp("org.openoffice.Office.UI", "GenericCommands", node("UserInterface", node("Commands",
     node(".uno:PanelessTable", prop("Label", "s", "Insert Table", loc=True) + prop("Properties", "i", 1), op="replace") +
     node("paneless.office:New", prop("Label", "s", "New", loc=True) + prop("Properties", "i", 1), op="replace") +
     node("paneless.office:NewDialog", prop("Label", "s", "~New...", loc=True) + prop("Properties", "i", 1), op="replace"))))
comp("org.openoffice.Office", "ProtocolHandler", node("HandlerSet", node("org.paneless.office.Commands",
     '<prop oor:name="Protocols" oor:type="oor:string-list"><value>paneless.office:* vnd.sun.star.script.paneless:*</value></prop>', op="replace")))
# LibreOffice looks for pictures of .uno: commands only; make-startmodule.py takes ours out of the icon theme
comp("org.openoffice.Office", "Addons", node("AddonUI", node("Images", "".join(node("org.paneless.office." + url.partition(":")[2].lower(),
     prop("URL", "s", url) + node("UserDefinedImages", "".join(
         prop(size, "s", f"file:///usr/lib/libreoffice/share/extensions/paneless-office/{pic}.png") for size in ("ImageSmallURL", "ImageBigURL"))),
     op="replace") for pic, url in (("new", "paneless.office:New"), ("new", "paneless.office:NewDialog"), ("table", ".uno:PanelessTable"))))))
comp("org.openoffice.Office.UI", "StartModuleWindowState", node("UIElements", node("States",
     node("private:resource/toolbar/standardbar",
          prop("DockPos", "s", "0,0") + prop("Docked", "b", True) + prop("Visible", "b", True) + prop("UIName", "s", "Standard", loc=True),
          op="replace"))))

xml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
       '<!-- PANELESS office/: Office 2000 defaults for LibreOffice. Generated by office/tools/make-xcd.py -->\n'
       '<oor:data xmlns:xs="http://www.w3.org/2001/XMLSchema" '
       'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
       'xmlns:oor="http://openoffice.org/2001/registry">'
       '<dependency file="main"/><dependency file="writer"/><dependency file="calc"/><dependency file="impress"/>\n'
       + "\n".join(parts) + "\n</oor:data>\n")
open(OUT, "w").write(xml)
print("wrote", OUT, len(xml))
