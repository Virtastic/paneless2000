#!/usr/bin/python3
"""Menu of an equation that is open in a document: LibreOffice's, with the signs and formulas of its sidebar in a menu Insert (LibreOffice has them already behind
the right mouse button in the window where the equation is typed), without the commands for the sidebar, and with Office's Help menu.
usage: make-mathmenu.py [FOLDER]      FOLDER: LibreOffice's share/config/soffice.cfg/modules/smath as the package brings it"""
import os
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = 'rootfs/usr/lib/libreoffice/share/config/soffice.cfg/modules/smath/menubar/menubar.xml'
M = '{http://openoffice.org/2001/menu}'
ET.register_namespace('menu', M[1:-1])
OFF = ('.uno:Sidebar', '.uno:ElementsDockingWindow', '.uno:ToolbarMode', '.uno:OpenXMLFilterSettings', '.uno:ExtensionManager', '.uno:MacrosMenu')
HELP = (('.uno:HelpIndex', 'Microsoft Office ~Help'), None, ('paneless.office:WhatsThis', "What's ~This?"), None, ('.uno:About', '~About Microsoft Office'))


def main(src):
    p = os.path.join(src, 'menubar/menubar.xml')
    bar = ET.parse(p + '.distrib' if os.path.exists(p + '.distrib') else p).getroot()
    signs = ET.parse(os.path.join(src, 'popupmenu/edit.xml')).getroot()
    menus = {e.get(M + 'id'): e[0] for e in bar}
    for name in ('.uno:ViewMenu', '.uno:ToolsMenu'):
        for e in list(menus[name]):
            if e.get(M + 'id') in OFF:
                menus[name].remove(e)
    top = ET.Element(M + 'menu', {M + 'id': '.uno:InsertMenu'})
    ET.SubElement(top, M + 'menupopup').extend([e for e in signs if e.tag == M + 'menu'])
    bar.insert([e.get(M + 'id') for e in bar].index('.uno:FormatMenu'), top)
    h = menus['.uno:HelpMenu']
    for e in list(h):
        h.remove(e)
    for x in HELP:
        ET.SubElement(h, M + 'menuitem', {M + 'id': x[0], M + 'label': x[1], M + 'style': 'text'}) if x else ET.SubElement(h, M + 'menuseparator')
    ET.indent(bar, ' ')
    out = os.path.join(HERE, 'office', OUT)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, 'w', encoding='utf-8') as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<!-- made by office/tools/make-mathmenu.py (based on LibreOffice, MPL 2.0) -->\n' + ET.tostring(bar, encoding='unicode') + '\n')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else '/usr/lib/libreoffice/share/config/soffice.cfg/modules/smath')
