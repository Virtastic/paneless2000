#!/usr/bin/python3
"""Word's boxes of round 24 (Symbol, Borders and Shading, Columns, Style, Bullets and Numbering, Drop Cap, Table Properties, Footnote and Endnote, Bookmark, Caption, Index and Tables,
Cross-reference, Envelopes and Labels, Change Case, Background), worked by the keyboard (XTEST), every result asked from the document.
In a throw-away machine, as the user, with a new Word and nothing else on the screen:
  paneless-office winword --writer --norestore --accept='pipe,name=probe;urp'
  word.py [STEP ...]          one line for each check; exit code 1 if one failed
Steps: menus columns symbol borders style lists dropcap table notes bookmark case caption index reference envelope background saved
menus: every box opens from its menu, is there within 3 seconds, and Esc changes nothing.  lists: wants Word's own lists (no ~/.config/paneless/lists.json).  saved: what a .doc keeps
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


def gone(*names):
    t = time.time()
    while any(n in windows() for n in names) and time.time() - t < 8:
        time.sleep(0.05)
    time.sleep(0.6)


MENU = {'Columns': 'o c', 'Symbol': 'i s', 'Borders and Shading': 'o b', 'Style': 'o s', 'Bullets and Numbering': 'o n', 'Drop Cap': 'o d', 'Table Properties': 'a r', 'Footnote and Endnote': 'i n', 'Bookmark': 'i k',
        'Caption': 'i c', 'Index and Tables': 'i d', 'Cross-reference': 'i r', 'Envelopes and Labels': 't e', 'Change Case': 'o e', 'Background': 'o k'}


def box(name, *work, end='Return', also=()):
    """the box by its menu; work: keys, or "'text" to be typed, or a number of seconds"""
    a, b = MENU[name].split()
    press('alt+' + a, b)
    t = wait(name)
    for k in work:
        if isinstance(k, (int, float)):
            time.sleep(k)
        elif k[0] == "'":
            write(k[1:])
        else:
            press(k)
    if end:
        press(end)
        gone(name, *also)
    return t


um = doc.UndoManager
undone = lambda n=1: (press(*['ctrl+z'] * n), time.sleep(0.5))
redone = lambda n=1: (press(*['ctrl+y'] * n), time.sleep(0.5))
steps_ = lambda: len(um.getAllUndoActionTitles())
family = lambda n: doc.StyleFamilies.getByName(n)


def parts(t):
    e = t.createEnumeration()
    while e.hasMoreElements():
        yield e.nextElement()


paras = lambda d=None: [p for p in parts((d or doc).Text) if p.supportsService('com.sun.star.text.Paragraph')]


def put(text):
    for s in (doc.DocumentIndexes, doc.TextFrames, doc.TextTables, doc.TextSections, doc.Bookmarks):
        while s.Count:
            s.getByIndex(0).dispose()
    doc.Text.String = ''
    c = doc.Text.createTextCursor()
    c.ParaStyleName, c.PageDescName, c.BreakType = 'Standard', 'Standard', uno.Enum('com.sun.star.style.BreakType', 'NONE')
    c.setAllPropertiesToDefault()
    c.PageDescName = 'Standard'
    for i, line in enumerate(text.split('\n')):
        if i:
            doc.Text.insertControlCharacter(c, 0, False)
        doc.Text.insertString(c, line, False)
    view.gotoStart(False)
    um.clear()
    frame.ContainerWindow.setFocus()
    time.sleep(0.4)


def pick(a, b=None, at=0, n=None):
    """paragraphs a to b chosen, or n letters from the letter "at" of paragraph a; n = 0: only the pointer"""
    c = doc.Text.createTextCursorByRange(paras()[a].Start)
    c.goRight(at, False)
    if n is None:
        c.gotoRange(paras()[a if b is None else b].End, True)
    else:
        c.goRight(n, True)
    view.gotoRange(c, False)


def table():
    put('Hello\nWorld')
    t = doc.createInstance('com.sun.star.text.TextTable')
    t.initialize(3, 3)
    e = doc.Text.createTextCursor()
    e.gotoEnd(False)
    doc.Text.insertTextContent(e, t, False)
    um.clear()
    view.gotoRange(t.getCellByName('B2').Text, False)
    return t


TEXT = 'One\nAlpha beta gamma delta\nTwo words\nThree\nLast line'


def state():
    # sorted: LibreOffice makes a built-in style when it is first asked for, and lists it last from then on
    st = family('PageStyles').getByName('Standard')
    return (doc.Text.String, um.getAllUndoActionTitles(), doc.isModified(), [p.ParaStyleName for p in paras()], [sorted(f.ElementNames) for f in (doc.TextTables, doc.TextSections, doc.TextFrames, doc.Bookmarks, family('PageStyles'), family('ParagraphStyles'))],
            doc.Footnotes.Count, doc.DocumentIndexes.Count, st.FillStyle.value, st.TextColumns.ColumnCount)


def menus():
    for name in MENU:
        if name == 'Table Properties':
            table()
        else:
            put(TEXT)
        doc.setModified(False)
        was = state()
        t = box(name, end='Escape')
        now = state()
        check('%s: open after %.1f s, Esc changes nothing' % (name, t), t < 3 and now == was, [(a, b) for a, b in zip(was, now) if a != b])


def columns():
    put(TEXT)
    cols = lambda: family('PageStyles').getByName('Standard').TextColumns
    box('Columns', 'alt+w', 'alt+b')
    check('Columns: two with a line between', cols().ColumnCount == 2 and cols().SeparatorLineIsOn and steps_() == 1, (cols().ColumnCount, um.getAllUndoActionTitles()))
    undone()
    check('Columns: Undo', cols().ColumnCount < 2, cols().ColumnCount)
    redone()
    check('Columns: Redo', cols().ColumnCount == 2, cols().ColumnCount)
    undone()


def symbol():
    put(TEXT)
    box('Symbol', 'alt+p', 'alt+i', 0.5, end='Escape')
    s = doc.Text.String
    check('Symbol: first special character is the Em Dash', s.startswith('\u2014One'), s[:6])
    undone()
    check('Symbol: Undo', doc.Text.String.startswith('One'), doc.Text.String[:6])


def borders():
    put(TEXT)
    pick(1, n=0)
    p = lambda: paras()[1]
    box('Borders and Shading', 'alt+x')
    check('Borders: Box around the paragraph', all(getattr(p(), k + 'Border').OuterLineWidth for k in ('Top', 'Bottom', 'Left', 'Right')) and steps_() == 1, um.getAllUndoActionTitles())
    undone()
    check('Borders: Undo', not p().TopBorder.OuterLineWidth)
    st = lambda: family('PageStyles').getByName('Standard')
    box('Borders and Shading', 'alt+p', 'alt+x')
    check('Page Border: Box', st().TopBorder.OuterLineWidth > 0 and st().LeftBorder.OuterLineWidth > 0)
    undone()
    check('Page Border: Undo', not st().TopBorder.OuterLineWidth)


def style():
    put(TEXT)
    pick(1, n=0)
    name = 'Aa test %d' % (time.time() % 10000)
    box('Style', 'alt+n', 1.2, 'ctrl+a', "'" + name, 'Return', 1, 'alt+a', end=None)
    gone('New Style', 'Style')
    check('Style: a new one, applied to the paragraph', family('ParagraphStyles').hasByName(name) and paras()[1].ParaStyleName == name, paras()[1].ParaStyleName)
    box('Style', 'alt+d', 1, 'alt+y', 1, end='Escape', also=('Microsoft Word -',))
    check('Style: Delete', not family('ParagraphStyles').hasByName(name))


def lists():
    put(TEXT)
    pick(1, 3)
    marks = lambda: [p.ListLabelString if p.NumberingIsNumber else None for p in paras()]
    kinds = lambda: [{x.Name: x.Value for x in p.NumberingRules.getByIndex(0)}['NumberingType'] if p.NumberingRules else None for p in paras()]
    box('Bullets and Numbering', 'alt+n', 'Right')
    check('Numbering: three lines', kinds()[1:4] == [4, 4, 4] and marks()[1][:1] == '1' and marks()[3][:1] == '3' and steps_() == 1, (kinds(), marks()))
    undone()
    check('Numbering: Undo', not any(paras()[i].NumberingRules for i in (1, 2, 3)))
    redone()
    check('Numbering: Redo', kinds()[1:4] == [4, 4, 4] and marks()[3][:1] == '3', (kinds(), marks()))
    box('Bullets and Numbering', 'alt+b', 'Right', 'Right')              # from no picture to None, then to the first
    check('Bullets: the same lines', kinds()[1:4] == [6, 6, 6], kinds())


def dropcap():
    put(TEXT)
    pick(1, n=0)
    f = lambda: paras()[1].DropCapFormat
    box('Drop Cap', 'alt+d', 'alt+l', 'ctrl+a', "'4")
    check('Drop Cap: four lines', f().Lines == 4 and steps_() == 1, f().Lines)
    undone()
    check('Drop Cap: Undo', f().Lines < 2, f().Lines)


def notes():
    put(TEXT)
    pick(1, at=5, n=0)
    box('Footnote and Endnote')
    check('Footnote', doc.Footnotes.Count == 1 and steps_() == 1, doc.Footnotes.Count)
    pick(2, at=3, n=0)
    box('Footnote and Endnote', 'alt+e')
    check('Endnote', doc.Endnotes.Count == 1, doc.Endnotes.Count)
    undone(2)
    check('Notes: Undo', not doc.Footnotes.Count and not doc.Endnotes.Count, (doc.Footnotes.Count, doc.Endnotes.Count))


def bookmark():
    put(TEXT)
    pick(1, at=6, n=4)
    box('Bookmark', "'here")
    check('Bookmark: Add', doc.Bookmarks.ElementNames == ('here',) and doc.Bookmarks.getByName('here').Anchor.String == 'beta', doc.Bookmarks.ElementNames)
    view.gotoEnd(False)
    box('Bookmark', 'Tab', 'Home', 'space', 'alt+g', 0.5, end='Escape')
    check('Bookmark: Go To', view.String == 'beta' or doc.Text.compareRegionStarts(view, doc.Bookmarks.getByName('here').Anchor) == 0, view.String)
    undone()
    check('Bookmark: Undo', not doc.Bookmarks.Count, doc.Bookmarks.ElementNames)


def case():
    put(TEXT)
    for letter, want in (('u', 'ALPHA BETA GAMMA DELTA'), ('t', 'Alpha Beta Gamma Delta'), ('o', 'aLPHA BETA GAMMA DELTA'), ('l', 'alpha beta gamma delta')):
        pick(1)
        n = steps_()
        box('Change Case', 'alt+' + letter)
        got = paras()[1].String
        undone()
        check('Change Case: %s, and Undo' % want, got == want and steps_() == n and paras()[1].String == 'Alpha beta gamma delta', (got, paras()[1].String))


def caption():
    put(TEXT)
    pick(1, n=0)
    box('Caption', "' Map")
    q = [p for p in paras() if p.ParaStyleName in ('Caption', 'caption', 'Figure')]
    check('Caption: Figure 1 Map', len(q) == 1 and q[0].String == 'Figure 1 Map' and steps_() == 1, [(p.String, p.ParaStyleName) for p in paras()])
    undone()
    check('Caption: Undo', 'Figure 1' not in doc.Text.String)


def headings():
    put('Intro\nChapter one\nAristotle was a man\nPart one\nMore words\nChapter two\nLast')
    q = paras()
    q[1].ParaStyleName = q[5].ParaStyleName = 'Heading 1'
    q[3].ParaStyleName = 'Heading 2'
    view.gotoStart(False)
    um.clear()


def index():
    headings()
    box('Index and Tables', 'alt+c', also=('Microsoft Word -',))
    s = doc.DocumentIndexes.getByIndex(0).Anchor.String if doc.DocumentIndexes.Count else ''
    check('Table of Contents: three rows with pages', [r.split('\t')[0] for r in s.split('\n')] == ['Chapter one', 'Part one', 'Chapter two'] and '\t1' in s and steps_() == 1, s)
    undone()
    check('Table of Contents: Undo', not doc.DocumentIndexes.Count)
    pick(2, at=0, n=9)
    box('Index and Tables', 'alt+k', end=None)
    wait('Mark Index Entry')
    press('alt+m')
    time.sleep(0.8)
    press('Escape')
    gone('Mark Index Entry')
    view.gotoEnd(False)
    box('Index and Tables')
    s = doc.DocumentIndexes.getByIndex(0).Anchor.String if doc.DocumentIndexes.Count else ''
    check('Index: the marked word', 'Aristotle' in s, s)


def reference():
    headings()
    view.gotoEnd(False)
    press('alt+i', 'r')
    wait('Cross-reference')
    press('alt+t', 'Home')
    for _ in range(12):
        if doc.Text.String.endswith('LastChapter one'):
            break
        press('Down', 'alt+i')
        time.sleep(0.7)
        if not doc.Text.String.endswith('Last'):
            break
    press('Escape')
    gone('Cross-reference')
    check('Cross-reference: the text of a heading, as a field', doc.Text.String.endswith('LastChapter one') and doc.TextFields.createEnumeration().hasMoreElements(), doc.Text.String[-30:])
    undone()
    check('Cross-reference: Undo', doc.Text.String.endswith('Last'), doc.Text.String[-20:])


def table_():
    t = table()
    box('Table Properties', 'alt+w', 'Tab', 'ctrl+a', "'4", 'alt+c')
    check('Table Properties: 4 inches, centred', abs(t.Width - 10160) < 30 and t.HoriOrient == 2 and steps_() == 1, (t.Width, t.HoriOrient))
    undone()
    check('Table Properties: Undo', t.HoriOrient != 2, t.HoriOrient)
    box('Table Properties', 'alt+r', 'alt+s', 'Tab', 'ctrl+a', "'0.5")
    r = t.Rows.getByIndex(1)
    check('Table Properties: height of the row', abs(r.Height - 1270) < 10, r.Height)


def envelope():
    put('Ann Example\n12 High Street\nSpringfield\n\nDear Ann')
    box('Envelopes and Labels', 'alt+a', end=None)
    gone('Envelopes and Labels')
    f = doc.TextFrames
    names = [family('PageStyles').getByName(n) for n in ('Envelope',) if family('PageStyles').hasByName(n)]
    check('Envelope: a page of its own with the address', frame.Controller.PageCount == 2 and f.Count == 1 and f.getByIndex(0).String.startswith('Ann Example') and names and names[0].Width == 24130 and steps_() == 1, (frame.Controller.PageCount, f.ElementNames, um.getAllUndoActionTitles()))
    undone()
    check('Envelope: Undo', frame.Controller.PageCount == 1 and not f.Count, (frame.Controller.PageCount, f.ElementNames))
    n = frames.Count
    box('Envelopes and Labels', 'alt+l', 'alt+d', end=None)
    gone('Envelopes and Labels')
    time.sleep(2)
    new_ = next((x for x in (frames.getByIndex(i) for i in range(frames.Count)) if x.getController() and x.Controller.Model.TextTables.Count and x.Controller.Model.RuntimeUID != doc.RuntimeUID), None)
    t = new_ and new_.Controller.Model.TextTables.getByIndex(0)
    check('Labels: a new document of 30 labels on one page', frames.Count == n + 1 and t and t.Rows.Count == 10 and t.getCellByName('E10').String.startswith('Ann Example') and new_.Controller.PageCount == 1, frames.Count)
    if new_:
        new_.Controller.Model.setModified(False)
        new_.Controller.Model.close(True)
        time.sleep(1)
        frame.ContainerWindow.setFocus()


def background():
    put(TEXT)
    st = lambda: family('PageStyles').getByName('Standard')
    box('Background', 'Tab', 'Right', 'Right')
    check('Background: Brown on every page', st().FillStyle.value == 'SOLID' and st().FillColor == 0x993300 and steps_() == 1, (st().FillStyle.value, hex(st().FillColor)))
    undone()
    check('Background: Undo', st().FillStyle.value == 'NONE', st().FillStyle.value)


def saved():
    put(TEXT)
    pick(1, n=0)
    box('Borders and Shading', 'alt+x')
    pick(2, 3)
    box('Bullets and Numbering', 'alt+n', 'Right')
    pick(4, n=0)
    box('Drop Cap', 'alt+d')
    pick(1, at=6, n=4)
    box('Bookmark', "'here")
    p = lambda n, v: PropertyValue(n, 0, v, uno.Enum('com.sun.star.beans.PropertyState', 'DIRECT_VALUE'))
    doc.storeToURL('file:///tmp/word-test.doc', (p('FilterName', 'MS Word 97'),))
    d = new('com.sun.star.frame.Desktop').loadComponentFromURL('file:///tmp/word-test.doc', '_blank', 0, (p('Hidden', True),))
    q = paras(d)
    check('.doc keeps border, numbers, drop cap, bookmark', q[1].TopBorder.OuterLineWidth > 0 and [x.ListLabelString[:1] for x in q[2:4]] == ['1', '2'] and any(x.DropCapFormat.Lines > 1 for x in q[4:]) and 'here' in d.Bookmarks.ElementNames,
          [(x.String, x.ListLabelString, x.DropCapFormat.Lines, x.TopBorder.OuterLineWidth) for x in q])
    d.close(True)
    os.unlink('/tmp/word-test.doc')


ALL = dict(menus=menus, columns=columns, symbol=symbol, borders=borders, style=style, lists=lists, dropcap=dropcap, table=table_, notes=notes, bookmark=bookmark, case=case, caption=caption, index=index, reference=reference,
           envelope=envelope, background=background, saved=saved)
for s in sys.argv[1:] or ALL:
    try:
        ALL[s]()
    except Exception as e:
        check('%s broke off: %r' % (s, e), False)
        press('Escape', 'Escape')
put('')
doc.setModified(False)
sys.exit(1 if bad else 0)
