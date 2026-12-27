#!/usr/bin/env python3
"""make-chartmenu.py: the menu bar of an opened chart (modules/schart/menubar/menubar.xml) as Excel 2000's Chart Menu Bar: the worksheet's menus with Chart in
place of Data (Microsoft KB 213552 lists the entries, their letters and their order).  Run it after every change of Excel's menu bar; make changes of the
Chart menu here, never in the XML.  libment2k-officedlg.so (chart_menu) presses these entries from the chart's right-click menus: a new label goes there, too."""
import os, re
HERE = os.path.dirname(os.path.abspath(__file__))
MODULES = os.path.join(HERE, "../../office-excel/rootfs/usr/lib/libreoffice/share/config/soffice.cfg/modules/")
t = open(MODULES + "scalc/menubar/menubar.xml", encoding="utf8").read()


def item(command, label, picture=False):
    return '   <menu:menuitem menu:id="%s" menu:label="%s"%s/>\n' % (command, label, '' if picture else ' menu:style="text"')


LINE = "   <menu:menuseparator/>\n"
menus = re.findall(r' <menu:menu menu:id="[^"]+" menu:label="[^"]+">\n.*?\n </menu:menu>\n', t, re.S)
by = {re.search(r'menu:label="([^"]+)"', m).group(1): m for m in menus}
assert list(by) == ["~File", "~Edit", "~View", "~Insert", "F~ormat", "~Tools", "~Data", "~Window", "~Help"], list(by)


def change(menu, old, new):
    assert by[menu].count(old) == 1, (menu, old)
    by[menu] = by[menu].replace(old, new)


# what is taken away: Clear > All of a chart takes away what is chosen in it
change("~Edit", '".uno:Delete"', '"ment2k.office:Chart?Clear"')
for c in ('~Formats', '~Contents', 'Co~mments'):
    by["~Edit"] = re.sub(r' *<menu:menuitem [^>]*menu:label="%s"[^>]*/>\n' % c, '', by["~Edit"])
by["~Edit"] = by["~Edit"].replace('".uno:Repeat"', '".uno:Redo"')
change("~View", LINE + '   <menu:menuitem menu:id=".uno:FullScreen"', LINE + item(".uno:NoChartSized", "Sized with ~Window") + item(".uno:NoChartWindow", "Ch~art Window")
       + LINE + '   <menu:menuitem menu:id=".uno:FullScreen"')
cells = re.search(r' *<menu:menuitem menu:id=".uno:FormatCellDialog"[^>]*/>\n.*(?=   <menu:menu menu:id=".uno:SheetMenu")', by["F~ormat"], re.S).group(0)
change("F~ormat", cells, item(".uno:FormatSelection", "S~elected Object...", True))
by["F~ormat"] = re.sub(r'   <menu:menuseparator/>\n   <menu:menuitem menu:id=".uno:AutoFormat".*?(?=  </menu:menupopup>)', '', by["F~ormat"], flags=re.S)
by["~Data"] = (' <menu:menu menu:id=".uno:ChartMenu" menu:label="~Chart">\n  <menu:menupopup>\n' + item(".uno:DiagramType", "Chart ~Type...", True)
               + item(".uno:DataRanges", "~Source Data...") + item("ment2k.office:Chart?Options", "Chart ~Options...") + item("ment2k.office:Chart?Location", "~Location...")
               + LINE + item(".uno:DiagramData", "~Add Data...") + item(".uno:InsertMenuTrendlines", "Add T~rendline...") + item(".uno:View3D", "3-D ~View...")
               # these two only for the right-click menu: the module hides them here (Excel 2000 has them in that menu alone)
               + item("ment2k.office:Chart?Front", "Bring to Fron~t") + item("ment2k.office:Chart?Back", "Send to Bac~k")
               # not in Excel's menu: there the error bars and the order of the series are pages of Format Data Series, which LibreOffice's does not have
               + LINE + item(".uno:InsertMenuYErrorBars", "Y ~Error Bars...") + item(".uno:InsertMenuXErrorBars", "~X Error Bars...")
               + '  </menu:menupopup>\n </menu:menu>\n')
head = t[:t.index(menus[0])]
os.makedirs(MODULES + "schart/menubar", exist_ok=True)
open(MODULES + "schart/menubar/menubar.xml", "w", encoding="utf8").write(head + "".join(by.values()) + "</menu:menubar>\n")
