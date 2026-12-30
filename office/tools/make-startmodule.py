#!/usr/bin/python3
"""Menus and toolbar of the window without a document (LibreOffice's StartModule), from the ones of Word, Excel and PowerPoint.
Office 2000 keeps its window with all menus and an empty grey workspace when the last document is closed. LibreOffice has one such
window for all programs, so the menu between Tools and Window is there three times (Table, Data, Slide Show) and
libpaneless-officedlg.so shows the one of the program that was open last. Commands without a document are greyed by LibreOffice.
usage: make-startmodule.py            (run it again after a change of office-word's, office-excel's or office-ppt's menus)"""
import copy
import os
import xml.etree.ElementTree as ET
import zipfile

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CFG = 'rootfs/usr/lib/libreoffice/share/config/soffice.cfg/modules'
M, T, X = 'http://openoffice.org/2001/menu', 'http://openoffice.org/2001/toolbar', 'http://www.w3.org/1999/xlink'
for k, v in (('menu', M), ('toolbar', T), ('xlink', X)):
    ET.register_namespace(k, v)
NEW = 'paneless.office:New'                                   # share/extensions/paneless-office: a document of the program that was open last


def bar(folder, module):
    return ET.parse(os.path.join(HERE, folder, CFG, module, 'menubar/menubar.xml')).getroot()


def label(e):
    return (e.get('{%s}label' % M) or '').replace('~', '')


def main():
    word, excel, ppt = bar('office-word', 'swriter'), bar('office-excel', 'scalc'), bar('office-ppt', 'simpress')
    out = copy.deepcopy(word)
    names = [label(e) for e in out]
    at = names.index('Table')
    for extra in ([e for e in ppt if label(e) == 'Slide Show'] + [e for e in excel if label(e) == 'Data']):
        out.insert(at + 1, copy.deepcopy(extra))
    for e in list(out.iter()):                               # Object opens an empty list here: a greyed line, as in Word
        for i, c in enumerate(list(e)):
            if c.tag in ('{%s}menu' % M, '{%s}menuitem' % M) and c.get('{%s}id' % M) == '.uno:ObjectMenue':
                e.remove(c)
                e.insert(i, ET.Element('{%s}menuitem' % M, {'{%s}id' % M: '.uno:PanelessNone2', '{%s}label' % M: c.get('{%s}label' % M) or '~Object',
                                                            '{%s}style' % M: 'text'}))
    for e in out.iter('{%s}menuitem' % M):
        if e.get('{%s}id' % M) == '.uno:OpenFromWriter':
            e.set('{%s}id' % M, '.uno:Open')
        if e.get('{%s}id' % M) == '.uno:CloseDoc':          # nothing to close: greyed, but LibreOffice would close the window
            e.set('{%s}id' % M, '.uno:PanelessNone')
    top = os.path.join(HERE, 'office', CFG, 'StartModule')
    os.makedirs(top + '/menubar', exist_ok=True)
    os.makedirs(top + '/toolbar', exist_ok=True)
    note = '<!-- made by office/tools/make-startmodule.py from the menus of Word, Excel and PowerPoint (based on LibreOffice, MPL 2.0) -->\n'
    with open(top + '/menubar/menubar.xml', 'w', encoding='utf-8') as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n' + note + ET.tostring(out, encoding='unicode') + '\n')
    std = ET.parse(os.path.join(HERE, 'office-word', CFG, 'swriter/toolbar/standardbar.xml')).getroot()
    for e in std:
        if e.get('{%s}href' % X) == '.uno:AddDirect':
            e.set('{%s}href' % X, NEW)
        if e.get('{%s}href' % X) == '.uno:OpenFromWriter':
            e.set('{%s}href' % X, '.uno:Open')
        if e.get('{%s}href' % X) == '.uno:InsertTable':     # Writer's own command: no picture without a document
            e.set('{%s}href' % X, '.uno:PanelessTable')
    with open(top + '/toolbar/standardbar.xml', 'w', encoding='utf-8') as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n' + note + ET.tostring(std, encoding='unicode') + '\n')
    with zipfile.ZipFile(os.path.join(HERE, 'office/rootfs/usr/lib/libreoffice/share/config/images_office2000.zip')) as z:
        for name, pic in (('new', 'adddirect'), ('table', 'inserttable')):
            with open(os.path.join(HERE, 'office/rootfs/usr/lib/libreoffice/share/extensions/paneless-office/%s.png' % name), 'wb') as f:
                f.write(z.read('cmd/sc_%s.png' % pic))
    print([label(e) for e in out])


main()
