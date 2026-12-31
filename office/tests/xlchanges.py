#!/usr/bin/python3
"""Excel's Tools > Track Changes > Accept or Reject Changes (release 25), worked by keyboard (XTEST), every result asked from the document.
In a throw-away machine, as the user, with a new Excel and nothing else on the screen:
  paneless-office excel --calc --norestore --accept='pipe,name=probe;urp'
  xlchanges.py           one line for each check; exit code 1 if one failed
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


def enter(name, what):
    go(name)
    p = PropertyValue()
    p.Name, p.Value = 'StringName', what
    new('com.sun.star.frame.DispatchHelper').executeDispatch(frame, '.uno:EnterString', '', 0, (p,))
    time.sleep(0.2)


def start():
    press('alt+t', 't', 'a')
    wait('Select Changes to Accept or Reject')


def cells():
    time.sleep(0.8)
    return [sheet.getCellRangeByName(n).String for n in ('B1', 'B2', 'B3', 'D1', 'E1')]


FIRST = {'B1': '18', 'B2': '496', 'B3': '471', 'D1': 'text'}


def make():
    doc.RecordChanges = False                                   # forgets the changes of the step before
    time.sleep(0.5)
    sheet.getCellRangeByName('A1:H9').clearContents(1023)
    for k, v in FIRST.items():
        sheet.getCellRangeByName(k).Formula = v
    doc.RecordChanges = True
    for k, v in (('B1', '100'), ('B2', '200'), ('B3', ''), ('D1', 'other'), ('E1', 'new')):
        enter(k, v)


OLD, NEW = ['18', '496', '471', 'text', ''], ['100', '200', '', 'other', 'new']
make()
check('five changes', cells() == NEW, cells())
start()
press('Escape')
time.sleep(1)
check('Esc: nothing happens', cells() == NEW and 'Accept or Reject' not in windows() and 'Manage' not in windows(), (cells(), windows()))
start()
press('Return')
wait('Accept or Reject Changes')
time.sleep(0.5)
check("LibreOffice's own window is not to be seen", 'Manage Changes' not in windows(), windows())
check('the cell is chosen', doc.CurrentSelection.AbsoluteName == '$Sheet1.$B$1', doc.CurrentSelection.AbsoluteName)
press('alt+a')
time.sleep(1)
press('alt+r')
now = cells()
check('Accept the first, Reject the second', now == ['100', '496', '', 'other', 'new'], now)
press('alt+j')
now = cells()
check('Reject All: the others', now == ['100', '496', '471', 'text', ''], now)
time.sleep(0.5)
check('the window closes after the last', 'Accept or Reject' not in windows() and 'Manage' not in windows(), windows())
make()
start()
press('Return')
wait('Accept or Reject Changes')
time.sleep(0.5)
press('alt+c')
check('Accept All', cells() == NEW, cells())
time.sleep(0.5)
check('the window closes', 'Accept or Reject' not in windows(), windows())
make()
start()
press('alt+r')                                                  # the tick
press('Tab', 'ctrl+a')
for c in 'b1':
    key(c)
key('Shift_L', 1); key('semicolon'); key('Shift_L', 0)
for c in 'b2':
    key(c)
press('Return')
wait('Accept or Reject Changes')
time.sleep(0.5)
press('alt+j')
now = cells()
check('Where: only these cells', now == ['18', '496', '', 'other', 'new'], now)
time.sleep(0.5)
start()
press('Return')
wait('Accept or Reject Changes')
time.sleep(0.5)
press('Escape')
time.sleep(0.8)
check('Close: the rest stays', cells() == ['18', '496', '', 'other', 'new'] and 'Manage' not in windows(), (cells(), windows()))
for what, keys, want in (('the original value of a cell changed twice', ('Home', 'alt+a'), '18'), ('the value in the middle', ('Home', 'Down', 'alt+a'), '100'),
                         ('the last one', ('alt+a',), '300'), ('Accept All keeps the last one', ('alt+c',), '300'), ('Reject All gives back the original one', ('alt+j',), '18')):
    doc.RecordChanges = False                                   # this cell alone: it would come after the other changes
    time.sleep(0.5)
    sheet.getCellRangeByName('B1').Formula = '18'
    doc.RecordChanges = True
    enter('B1', '100')
    enter('B1', '300')
    start()
    press('Return')
    wait('Accept or Reject Changes')
    time.sleep(0.6)
    press(*keys)
    time.sleep(1)
    now = cells()
    check(what, now[0] == want, now)
    if 'Accept or Reject' in windows():
        press('Escape')
        time.sleep(0.6)
sys.exit(1 if bad else 0)
