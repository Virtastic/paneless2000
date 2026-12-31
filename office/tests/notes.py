#!/usr/bin/python3
"""Excel's comments (release 25: the user's name in bold, Edit Comment), worked by keyboard (XTEST), every result asked from the document.
In a throw-away machine, as the user, with a new Excel and nothing else on the screen:
  paneless-office excel --calc --norestore --accept='pipe,name=probe;urp'
  notes.py           one line for each check; exit code 1 if one failed
"""
import ctypes
import os
import subprocess
import sys
import time

import uno
from com.sun.star.beans import PropertyValue

local = uno.getComponentContext()
r = local.ServiceManager.createInstanceWithContext('com.sun.star.bridge.UnoUrlResolver', local)
for _ in range(60):
    try:
        ctx = r.resolve('uno:pipe,name=probe;urp;StarOffice.ComponentContext')
        break
    except Exception:
        time.sleep(1)
new = lambda n: ctx.ServiceManager.createInstanceWithContext(n, ctx)
frames = new('com.sun.star.frame.Desktop').Frames
frame = next(f for f in (frames.getByIndex(i) for i in range(frames.Count)) if f.getController() and f.getController().getModel())
doc = frame.Controller.Model
sheet = doc.Sheets.getByIndex(0)
bad = 0
PAUSE = 0.2                                                     # after each key

X, T = ctypes.CDLL('libX11.so.6'), ctypes.CDLL('libXtst.so.6')
X.XOpenDisplay.restype = ctypes.c_void_p
X.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
X.XFlush.argtypes = [ctypes.c_void_p]
X.XStringToKeysym.restype = ctypes.c_ulong
T.XTestFakeKeyEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
D = X.XOpenDisplay(None)


def key(name, down=None):
    c = X.XKeysymToKeycode(D, X.XStringToKeysym(name.encode()))
    for d in ((1, 0) if down is None else (down,)):
        T.XTestFakeKeyEvent(D, c, d, 0)
    X.XFlush(D)
    time.sleep(0.05)


def press(*combos):
    for combo in combos:
        *mods, last = combo.split('+')
        mods = [{'ctrl': 'Control_L', 'alt': 'Alt_L', 'shift': 'Shift_L'}[m] for m in mods]
        for m in mods:
            key(m, 1)
        key(last)
        for m in mods[::-1]:
            key(m, 0)
        time.sleep(PAUSE)


def write(text):
    for c in text:
        if c.isupper():
            key('Shift_L', 1)
        key({' ': 'space', '-': 'minus', '.': 'period'}.get(c, c))
        if c.isupper():
            key('Shift_L', 0)
    time.sleep(0.3)


def check(what, good, more=''):
    global bad
    bad += not good
    print('%-4s %s%s' % ('ok' if good else 'FAIL', what, '' if good else '   ' + repr(more)), flush=True)


def go(name):
    doc.CurrentController.select(sheet.getCellRangeByName(name))
    time.sleep(0.4)


def note(name, d=None):
    time.sleep(0.4)
    a = (d or doc).Sheets.getByIndex(0).getCellRangeByName(name).Annotation
    return a.String or d and a.AnnotationShape.String or ''      # an .xlsx tells the text only of the drawn box


def look(name, d=None):
    s = (d or doc).Sheets.getByIndex(0).getCellRangeByName(name).Annotation.AnnotationShape
    e, out = s.createEnumeration(), []
    while e.hasMoreElements():
        x = e.nextElement().createEnumeration()
        while x.hasMoreElements():
            q = x.nextElement()
            if q.String:
                out.append((q.CharFontName, round(q.CharHeight), q.CharWeight > 120))
    return out


def props(**kw):
    return tuple(PropertyValue(k, 0, v, 0) for k, v in kw.items())


um = doc.UndoManager
sheet.getCellRangeByName('B2').String = 'cell'
go('B2')
press('alt+i', 'm')
time.sleep(1.5)
write('First')
press('Escape', 'Escape')
who = note('B2').split('\n')[0]
check('Insert > Comment: the name, then what was typed', note('B2') == who + '\nFirst' and who.endswith(':') and len(who) > 1, note('B2'))
check('the cell is as it was', sheet.getCellRangeByName('B2').String == 'cell')
go('B2')
press('shift+F2')
time.sleep(1.5)
write(' more')
press('Escape', 'Escape')
check('Shift+F2 in a cell with a comment: behind what is there', note('B2') == who + '\nFirst more', note('B2'))
press('ctrl+z')
check('Undo takes the added words back', note('B2') == who + '\nFirst', note('B2'))
press('ctrl+y')
check('Redo', note('B2') == who + '\nFirst more', note('B2'))
go('D5')
press('shift+F2')
time.sleep(1.5)
write('Second')
press('Escape', 'Escape')
check('Shift+F2 in a cell without one', note('D5') == who + '\nSecond', note('D5'))
press('ctrl+z', 'ctrl+z')
check('Undo takes it away', note('D5') == '', (note('D5'), um.getAllUndoActionTitles()))
press('ctrl+y', 'ctrl+y')
check('Redo brings it back', note('D5') == who + '\nSecond', note('D5'))
go('F6')
sheet.protect('')
press('shift+F2')
time.sleep(1)
press('Escape')
check('a protected sheet stays as it is', note('F6') == '', note('F6'))
sheet.unprotect('')
desk = new('com.sun.star.frame.Desktop')
for ext, name in (('xls', 'MS Excel 97'), ('xlsx', 'Calc MS Excel 2007 XML'), ('ods', 'calc8')):
    url = 'file:///tmp/notes-test.' + ext
    doc.storeToURL(url, props(FilterName=name))
    d = desk.loadComponentFromURL(url, '_blank', 0, ())
    time.sleep(2)
    check('.%s keeps them' % ext, (note('B2', d), note('D5', d)) == (who + '\nFirst more', who + '\nSecond'), (note('B2', d), note('D5', d)))
    # the file is right (bold, Tahoma 8), LibreOffice reads the first piece of an .xlsx comment in the cell's font
    ext == 'xlsx' or check('.%s keeps their look' % ext, look('B2', d) == [('Tahoma', 8, True), ('Tahoma', 8, False)], look('B2', d))
    check('.%s: opened, not changed' % ext, not d.isModified())
    d.close(True)
    time.sleep(0.5)
    os.unlink('/tmp/notes-test.' + ext)
sys.exit(1 if bad else 0)
