#!/usr/bin/python3
"""Word's style Normal: documents of releases 1 to 24 (style "Normal1" or a second "Normal") open with one Normal, look as before, are not marked as changed and have no undo step;
a style of the user's own stays.  In a throw-away machine, as the user, with a new Word:
  paneless-office winword --writer --norestore --accept='pipe,name=probe;urp'
  normal.py            exit code 1 if a check failed
normal/: written by release 24 itself, with looks.json = what every paragraph looked like there.  same: Normal untouched; changed: Normal modified by the user;
mixed: modified, and other text in the default style (both looks are real: the second name stays); user: the user made a red style named Normal1"""
import json
import os
import shutil
import sys
import tempfile
import time

import uno
from com.sun.star.beans import PropertyValue

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'normal')
FILTERS = {'doc': 'MS Word 97', 'docx': 'MS Word 2007 XML', 'rtf': 'Rich Text Format', 'odt': 'writer8'}
local = uno.getComponentContext()
r = local.ServiceManager.createInstanceWithContext('com.sun.star.bridge.UnoUrlResolver', local)
ctx = r.resolve('uno:pipe,name=probe;urp;StarOffice.ComponentContext')
desk = ctx.ServiceManager.createInstanceWithContext('com.sun.star.frame.Desktop', ctx)
bad = 0


def pv(n, v):
    p = PropertyValue()
    p.Name, p.Value = n, v
    return p


def check(what, good, more=''):
    global bad
    bad += not good
    print('%-4s %s%s' % ('ok' if good else 'FAIL', what, '' if good else '   ' + repr(more)), flush=True)


def load(path):
    d = desk.loadComponentFromURL(uno.systemPathToFileUrl(path) if path[0] == '/' else path, '_blank', 0, ())
    time.sleep(1)
    return d


def each(t):
    e = t.createEnumeration()
    while e.hasMoreElements():
        yield e.nextElement()


def look(d):
    out = []

    def walk(t, where):
        for p in each(t):
            if p.supportsService('com.sun.star.text.TextTable'):
                for n in p.CellNames:
                    walk(p.getCellByName(n), where + n)
            else:
                out.append([where, p.String[:14], p.CharFontName, p.CharHeight, p.CharWeight, p.CharPosture.value, p.CharColor, p.ParaTopMargin, p.ParaBottomMargin, p.ParaFirstLineIndent, p.ParaAdjust.value
                            if hasattr(p.ParaAdjust, 'value') else p.ParaAdjust])
    walk(d.Text, '')
    st = d.StyleFamilies.getByName('PageStyles').getByName('Standard')
    if st.HeaderIsOn:
        walk(st.HeaderText, 'head')
    for i in range(d.Footnotes.Count):
        walk(d.Footnotes.getByIndex(i), 'note')
    return out


def styles(d):
    return d.StyleFamilies.getByName('ParagraphStyles')


def left(d):
    return [n for n in styles(d).ElementNames if n.startswith('Normal')]


tmp = tempfile.mkdtemp()
before = json.load(open(HERE + '/looks.json'))
d = load('private:factory/swriter')
check('a new document: one Normal, shown as Normal', left(d) == [] and styles(d).getByName('Standard').DisplayName == 'Normal' and d.Text.createEnumeration().nextElement().ParaStyleName == 'Standard', left(d))
d.Text.setString('text')
for x, f in FILTERS.items():
    p = '%s/new.%s' % (tmp, x)
    d.storeToURL('file://' + p, (pv('FilterName', f),))
    e = load(p)
    check('new document as .%s and back' % x, left(e) == [] and next(each(e.Text)).ParaStyleName == 'Standard' and not e.isModified(), left(e))
    e.close(True)
d.close(True)
for kind in 'same', 'changed', 'mixed', 'user':
    for x, f in FILTERS.items():
        p = shutil.copy('%s/%s.%s' % (HERE, kind, x), tmp)
        d = load(p)
        what = '%s.%s' % (kind, x)
        check(what + ': ' + ('one Normal' if kind in ('same', 'changed') else 'the second style stays'), bool(left(d)) == (kind in ('mixed', 'user')), left(d))
        check(what + ': same look, not modified, nothing to undo', look(d) == before[kind + x][0] and not d.isModified() and not d.UndoManager.isUndoPossible(),
              [z for z in zip(before[kind + x][0], look(d)) if z[0] != z[1]][:2])
        if kind in ('same', 'changed') and x != 'rtf':
            check(what + ': Normal follows a heading', styles(d).getByName('Heading 1').FollowStyle == 'Standard', styles(d).getByName('Heading 1').FollowStyle)
        if kind != 'mixed':                                    # save it again: it stays so
            d.storeToURL('file://%s/again.%s' % (tmp, x), (pv('FilterName', f),))
            e = load('%s/again.%s' % (tmp, x))
            check(what + ': saved and opened again', left(e) == left(d) and [a[:7] for a in look(e)] == [a[:7] for a in look(d)], (left(e), look(e)))
            e.close(True)
        d.close(True)
shutil.rmtree(tmp)
sys.exit(bad > 0)
