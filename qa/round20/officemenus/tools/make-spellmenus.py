#!/usr/bin/env python3
"""make-spellmenus.py SW.ui EDITENG.ui OUT: the menu of a misspelled word as in Word 2000 (office-word/refs: csun): suggestions, Ignore All, Add, AutoCorrect, Language, Spelling...
SW.ui/EDITENG.ui are LibreOffice's modules/swriter/ui/spellmenu.ui and editeng/ui/spellmenu.ui. No entry is taken out (the program looks each one up by its id): those Word 2000 does not have are only not shown."""
import os, sys, xml.etree.ElementTree as E
sw, ed, out = sys.argv[1:4]
def prop(o, name, value):
    for p in o.findall('property'):
        if p.get('name') == name: p.text = value; return
    p = E.Element('property', {'name': name}); p.text = value; o.insert(0, p)
def make(src, dst, order, labels, hide):
    t = E.parse(src); menu = t.getroot().find('object'); kids = {c.find('object').get('id'): c for c in menu.findall('child')}
    for c in kids.values(): menu.remove(c)
    assert set(order) == set(kids), (set(order) ^ set(kids))
    for i in order: menu.append(kids[i])
    for i, l in labels.items():
        o = kids[i].find('object'); prop(o, 'label', l)
        for p in o.findall('property'):
            if p.get('name') == 'label': p.attrib.pop('translatable', None); p.attrib.pop('context', None)     # not looked up in the .mo files
            if p.get('name') == 'tooltip-text': o.remove(p)
    for i in hide: prop(kids[i].find('object'), 'visible', 'False')
    os.makedirs(os.path.dirname(dst), exist_ok=True); E.indent(t); t.write(dst, encoding='UTF-8', xml_declaration=True)
C = '/rootfs/usr/lib/libreoffice/share/config/soffice.cfg/'
make(sw, out + '/office-word' + C + 'modules/swriter/ui/spellmenu.ui',
     ['ignoreall', 'addmenu', 'add', 'separator1', 'correctmenu', 'langselection', 'langpara', 'spelldialog', 'separator2', 'correctdialog', 'separator3', 'accept', 'reject', 'next', 'prev'],
     {'ignoreall': '_Ignore All', 'addmenu': '_Add', 'add': '_Add', 'correctmenu': 'A_utoCorrect', 'langselection': '_Language'},
     ['langpara', 'separator2', 'correctdialog', 'separator3', 'accept', 'reject', 'next', 'prev'])
make(ed, out + '/office-word' + C + 'editeng/ui/spellmenu.ui',
     ['ignore', 'insert', 'add', 'menuitem1', 'autocorrect', 'check', 'autocorrectdlg'],
     {'ignore': '_Ignore All', 'insert': '_Add', 'add': '_Add', 'autocorrect': 'A_utoCorrect', 'check': '_Spelling...'}, ['autocorrectdlg'])
