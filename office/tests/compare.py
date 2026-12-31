#!/usr/bin/python3
"""Compare Documents and Merge Documents of Word, Merge Workbooks of Excel (release 25), worked by keyboard (XTEST), every result asked from the document.
In a throw-away machine, as the user, with a new Word (or Excel) and nothing else on the screen:
  paneless-office winword --writer --norestore --accept='pipe,name=probe;urp'          (or excel --calc)
  compare.py           one line for each check; exit code 1 if one failed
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
word = doc.supportsService('com.sun.star.text.TextDocument')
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
        key({' ': 'space', '-': 'minus', '.': 'period', '/': 'slash'}.get(c, c))
        if c.isupper():
            key('Shift_L', 0)
    time.sleep(0.3)


def check(what, good, more=''):
    global bad
    bad += not good
    print('%-4s %s%s' % ('ok' if good else 'FAIL', what, '' if good else '   ' + repr(more)), flush=True)


def windows():
    return subprocess.run(['wmctrl', '-l'], capture_output=True, text=True).stdout


def wait(name, s=12):
    """until the window is there; seconds since the last key of the menu went down"""
    t = time.time()
    while name not in windows() and time.time() - t < s:
        time.sleep(0.05)
    t = time.time() - t
    time.sleep(0.4)
    return t + PAUSE


def props(**kw):
    return tuple(PropertyValue(k, 0, v, 0) for k, v in kw.items())


def store(name, kind):
    doc.storeToURL('file:///tmp/' + name, props(FilterName=kind))


def changes():
    time.sleep(1)
    e, out = doc.Redlines.createEnumeration(), []
    while e.hasMoreElements():
        r = e.nextElement()
        c = r.RedlineStart.Text.createTextCursorByRange(r.RedlineStart)
        c.gotoRange(r.RedlineEnd, True)
        out.append((r.RedlineType, c.String))
    return out


def replace(old, new_):
    s = doc.createSearchDescriptor()
    s.SearchString = old
    doc.findFirst(s).String = new_


if word:
    DOC = 'MS Word 97'
    doc.Text.String = 'The quick brown fox.\rA second paragraph.\rThe end.'
    store('cmp-old.doc', DOC)
    doc.Text.String = 'The quick red fox.\rA second paragraph, longer.\rThe end.'
    press('alt+t', 't', 'c')
    wait('Select File to Compare')
    press('Escape')
    time.sleep(1)
    check('Compare: Esc changes nothing', changes() == [], changes())
    press('alt+t', 't', 'c')
    check('Compare: the title', wait('Select File to Compare With Current Document') < 5, windows())
    write('/tmp/cmp-old.doc')
    press('Return')
    time.sleep(2)
    now = changes()
    check('what only the open document has is inserted, what only the other one has is deleted',
          sorted(now) == sorted([('Insert', 'red'), ('Delete', 'brown'), ('Insert', ', longer')]), now)
    check("no window of LibreOffice's", 'Manage' not in windows(), windows())
    press('ctrl+z')
    check('Undo', changes() == [], changes())
    # two copies of one text, each with changes of its own
    BASE = 'One two three four five.\rSix seven eight nine ten.'
    doc.Text.String = BASE
    doc.RecordChanges = True
    replace('nine', 'NINE')
    store('cmp-copy.odt', 'writer8')
    doc.RecordChanges = False
    doc.Text.String = BASE
    doc.RecordChanges = True
    replace('two', 'TWO')
    before = changes()
    press('alt+t', 'd')
    check('Merge: the title', wait('Select File to Merge Into Current Document') < 5, windows())
    write('/tmp/cmp-copy.odt')
    press('Return')
    time.sleep(2)
    now = changes()
    check('Merge: the changes of both', len(before) == 2 and sorted(now) == sorted(before + [('Insert', 'NINE'), ('Delete', 'nine')]), (before, now))
    press('ctrl+z')
    check('Undo after a merge changes no text', 'TWO' in doc.Text.String and 'NINE' in doc.Text.String, doc.Text.String)
    new('com.sun.star.frame.DispatchHelper').executeDispatch(frame, '.uno:RejectAllTrackedChanges', '', 0, ())
    time.sleep(0.5)
    check('Reject All gives back the first text', doc.Text.String.replace('\r', '').split() == BASE.replace('\r', ' ').split(), doc.Text.String)
    check("no window of LibreOffice's", 'Manage' not in windows(), windows())
    press('alt+t', 't', 'c')                                    # straight after a merge: no window counted as active would end the program
    wait('Select File to Compare')
    write('/tmp/cmp-old.doc')
    press('Return')
    time.sleep(2)
    check('Compare after a merge', len(changes()) > 0 and 'Program Error' not in windows(), windows())
    names = 'cmp-old.doc', 'cmp-copy.odt'
else:
    sheet = doc.Sheets.getByIndex(0)

    def enter(name, what):
        doc.CurrentController.select(sheet.getCellRangeByName(name))
        new('com.sun.star.frame.DispatchHelper').executeDispatch(frame, '.uno:EnterString', '', 0, props(StringName=what))
        time.sleep(0.2)
    for i in range(5):
        sheet.getCellByPosition(0, i).Value = i
    store('cmp-base.ods', 'calc8')
    doc.RecordChanges = True
    enter('A2', '200')
    store('cmp-copy.ods', 'calc8')
    doc.RecordChanges = False
    sheet.getCellRangeByName('A2').Value = 1
    doc.RecordChanges = True
    enter('A4', '400')
    press('alt+t', 'w')
    check('Merge: the title', wait('Select Files to Merge Into Current Workbook') < 5, windows())
    write('/tmp/cmp-copy.ods')
    press('Return')
    time.sleep(3)
    now = [sheet.getCellByPosition(0, i).Value for i in range(5)]
    check('Merge: the changes of both', now == [0, 200, 2, 400, 4], now)
    check("no window of LibreOffice's", 'Manage' not in windows(), windows())
    names = 'cmp-base.ods', 'cmp-copy.ods'
for n in names:
    os.unlink('/tmp/' + n)
sys.exit(1 if bad else 0)
