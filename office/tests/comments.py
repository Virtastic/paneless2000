#!/usr/bin/python3
"""Word's comments (release 25: the pane at the bottom, the yellow text), worked by keyboard (XTEST), every result asked from the document.
In a throw-away machine, as the user, with a new Word and nothing else on the screen:
  paneless-office winword --writer --norestore --accept='pipe,name=probe;urp'
  comments.py           one line for each check; exit code 1 if one failed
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
view = frame.Controller.ViewCursor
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


def comments(d):
    e, out = d.TextFields.createEnumeration(), []
    while e.hasMoreElements():
        f = e.nextElement()
        if f.supportsService('com.sun.star.text.textfield.Annotation'):
            out.append((f.Anchor.String, f.Content, f.Author))
    return sorted(out)


def texts():
    time.sleep(0.6)
    return [c[:2] for c in comments(doc)]


def at(n):
    c = doc.Text.createTextCursor()
    c.gotoStart(False)
    c.goRight(n, False)
    view.gotoRange(c, False)
    time.sleep(0.3)


def props(**kw):
    return tuple(PropertyValue(k, 0, v, 0) for k, v in kw.items())


BODY = 'The quick brown fox jumps over the lazy dog.'
doc.Text.setString(BODY)
time.sleep(1)
at(6)
press('ctrl+alt+m')
time.sleep(1.5)
write('is it quick')
check('Insert Comment: on the word at the insertion point, typed in the pane', texts() == [('quick', 'is it quick')], texts())
check('the text itself is as it was', doc.Text.String == BODY, doc.Text.String)
check('the name of the user', comments(doc) and comments(doc)[0][2] != '', comments(doc))
time.sleep(2)                                                   # the step for Undo
write(' yes')
press('ctrl+z')
check('Undo in the pane takes back what was typed last', texts() == [('quick', 'is it quick')], texts())
press('ctrl+y')
check('Redo', texts() == [('quick', 'is it quick yes')], texts())
press('Return')
write('second line')
check('a comment of two lines', texts() == [('quick', 'is it quick yes\nsecond line')], texts())
press(*['BackSpace'] * 40)
check('the mark cannot be erased', texts() == [('quick', '')], texts())
write('new')
press('alt+shift+c')
time.sleep(0.6)
write('x')
check('Close: the keyboard is the document\'s again', len(doc.Text.String) == len(BODY) + 1, doc.Text.String)
press('ctrl+z')
check('Undo of that', doc.Text.String == BODY, doc.Text.String)
at(17)                                                          # the comment before it counts as a letter
press('shift+Right', 'shift+Right', 'shift+Right')
press('ctrl+alt+m')
time.sleep(1)
write('fox')
check('Insert Comment: on the chosen text', texts() == [('fox', 'fox'), ('quick', 'new')], texts())
press('alt+shift+c')
um = doc.UndoManager
check('steps of Undo are named', um.getCurrentUndoActionTitle() in ('Edit Comment', 'Insert Comment'), um.getAllUndoActionTitles())
press('ctrl+z', 'ctrl+z')
check('Undo takes the comment away', texts() == [('quick', 'new')], texts())
press('ctrl+y', 'ctrl+y')
check('Redo brings it back', texts() == [('fox', 'fox'), ('quick', 'new')], texts())
doc.storeToURL('file:///tmp/comments-test.rtf', props(FilterName='Rich Text Format'))
check('after a save they are the same', texts() == [('fox', 'fox'), ('quick', 'new')], texts())
press('ctrl+z', 'ctrl+z')
check('Undo after a save', texts() == [('quick', 'new')], texts())
press('ctrl+z', 'ctrl+z', 'ctrl+z')
check('and further back', texts()[0][0] == 'quick' and texts()[0][1].startswith('is it'), texts())
press('ctrl+y', 'ctrl+y', 'ctrl+y', 'ctrl+y', 'ctrl+y')
check('Redo after a save', texts() == [('fox', 'fox'), ('quick', 'new')], texts())
desk = new('com.sun.star.frame.Desktop')
for ext, name in (('doc', 'MS Word 97'), ('docx', 'MS Word 2007 XML'), ('rtf', 'Rich Text Format'), ('odt', 'writer8')):
    url = 'file:///tmp/comments-test.' + ext
    doc.storeToURL(url, props(FilterName=name))
    d = desk.loadComponentFromURL(url, '_blank', 0, ())
    time.sleep(2)
    check('.%s keeps them' % ext, [c[:2] for c in comments(d)] == [('fox', 'fox'), ('quick', 'new')], comments(d))
    check('.%s: opened, not changed; no notes at the edge' % ext, not d.isModified() and not d.CurrentController.ViewSettings.ShowAnnotations)
    d.close(True)
    time.sleep(0.5)
    os.unlink('/tmp/comments-test.' + ext)
sys.exit(1 if bad else 0)
