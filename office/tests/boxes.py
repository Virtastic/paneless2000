#!/usr/bin/python3
"""Word's own boxes (Word Count, Break, Insert Table, Page Numbers, Date and Time, Find and Replace, Go To, Font, Paragraph, Tabs, Page Setup) and Excel's Sort,
worked by the keyboard (XTEST), every result asked from the document.  In a throw-away machine, as the user, with a new Word and nothing else on the screen:
  paneless-office winword --writer --norestore --accept='pipe,name=probe;urp'
  (the same with excel --calc: only the step "sort")
  boxes.py [STEP ...]          one line for each check; exit code 1 if one failed
Steps: cancel count breaks table numbers date find replace goto font paragraph tabs page closing          (closing: last, it closes the document)
"""
import ctypes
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
view = frame.Controller.ViewCursor if word else None
steps = sys.argv[1:] or (['cancel', 'count', 'breaks', 'table', 'numbers', 'date', 'find', 'replace', 'goto', 'font', 'paragraph', 'tabs', 'page', 'closing'] if word else ['sort'])
bad = 0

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
        time.sleep(0.3)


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


def run(cmd):
    new('com.sun.star.frame.DispatchHelper').executeDispatch(frame, cmd, '', 0, ())
    time.sleep(1.5)


def put(text):
    """the document anew; what stood there is gone, its Undo list too"""
    for t in list(doc.TextTables.ElementNames):
        doc.TextTables.getByName(t).dispose()
    for t in list(doc.TextSections.ElementNames):
        doc.TextSections.getByName(t).dispose()
    doc.Text.String = ''
    c = doc.Text.createTextCursor()
    c.PageDescName, c.BreakType = 'Standard', uno.Enum('com.sun.star.style.BreakType', 'NONE')
    for i, line in enumerate(text.split('\n')):
        if i:
            doc.Text.insertControlCharacter(c, 0, False)
        doc.Text.insertString(c, line, False)
    view.gotoStart(False)
    doc.UndoManager.clear()
    frame.ContainerWindow.setFocus()
    time.sleep(0.4)


def state():
    styles = doc.StyleFamilies.getByName('PageStyles')
    return (doc.Text.String, doc.UndoManager.getAllUndoActionTitles(), doc.isModified(), doc.TextTables.ElementNames, doc.TextSections.ElementNames, styles.ElementNames,
            [(getattr(styles.getByName('Standard'), k)) for k in ('HeaderIsOn', 'FooterIsOn', 'NumberingType', 'FirstIsShared', 'TopMargin', 'LeftMargin', 'Width', 'IsLandscape')], len(fields()))


def fields():
    e, out = doc.TextFields.createEnumeration(), []
    while e.hasMoreElements():
        out.append(e.nextElement())
    return out


TEXT = 'One two three. one Two.\nfoo bar 123\n\nend of the one-off test'
FIND, REPLACE, GOTO = '.uno:SearchDialog', 'slot:5961', '.uno:GotoPage'
FONT, PARA, TABS = '.uno:FontDialog', '.uno:ParagraphDialog', 'paneless.office:Tabs'
PAGE = '.uno:PageDialog'


def cancel():
    put(TEXT)
    doc.setModified(False)
    for name, cmd, keys in (('Word Count', '.uno:WordCountDialog', ['alt+f', 'alt+f']), ('Break', '.uno:InsertBreak', ['alt+n']), ('Insert Table', '.uno:InsertTable', ['alt+r', '7']),
                            ('Page Numbers', '.uno:PageNumberWizard', ['alt+s']), ('Date and Time', '.uno:InsertDateField', ['Down', 'alt+u', 'alt+u']), ('Find', FIND, ['o', 'n']),
                            ('Replace', REPLACE, ['alt+i', 'x']), ('Go To', GOTO, ['1']), ('Font', FONT, ['alt+a', 'alt+k']), ('Paragraph', PARA, ['alt+b', '9']), ('Tabs', TABS, ['2', 'alt+s']), ('Page Setup', PAGE, ['2', 'alt+i', 'alt+s', 'alt+c'])):
        was = state()
        run(cmd)
        press(*keys)
        press('Escape')
        time.sleep(0.5)
        check('%s: Esc changes nothing' % name, state() == was, (state(), was))


def count():
    put(TEXT)
    was = state()
    press('alt+t', 'w')
    time.sleep(1.5)
    press('Escape')
    check('Tools > Word Count opens and leaves the document alone', state() == was, state())


def breaks():
    for k, name in (('p', 'Page break'), ('c', 'Column break'), ('w', 'Text wrapping break'), ('n', 'Next page'), ('t', 'Continuous'), ('e', 'Even page'), ('o', 'Odd page')):
        put(TEXT)
        view.gotoEnd(False)
        pages, sections = frame.Controller.PageCount, doc.TextSections.Count
        run('.uno:InsertBreak')
        press('alt+' + k, 'Return')
        time.sleep(1)
        write('after')
        s = doc.Text.String
        good = s.startswith(TEXT) and s.endswith('after')
        more = {'t': doc.TextSections.Count > sections, 'w': s == TEXT + '\nafter'}.get(k, k == 'c' or frame.Controller.PageCount > pages)
        check(name, good and more, (s, frame.Controller.PageCount, doc.TextSections.Count))


def table():
    put(TEXT)
    run('.uno:InsertTable')
    press('ctrl+a')
    write('3')
    press('alt+r', 'ctrl+a')
    write('4')
    press('Return')
    time.sleep(1)
    t = doc.TextTables
    check('a table of 3 columns and 4 rows', t.Count == 1 and (t.getByIndex(0).Columns.Count, t.getByIndex(0).Rows.Count) == (3, 4), t.ElementNames)
    check('one line in the Undo list', len(doc.UndoManager.getAllUndoActionTitles()) == 1, doc.UndoManager.getAllUndoActionTitles())
    press('ctrl+z')
    time.sleep(0.5)
    check('Undo takes it away', doc.TextTables.Count == 0 and doc.Text.String == TEXT, doc.Text.String)


def numbers():
    put(TEXT)
    style = doc.StyleFamilies.getByName('PageStyles').getByName('Standard')
    run('.uno:PageNumberWizard')
    press('Return')
    time.sleep(1)
    check('Page Numbers: a number in the footer, the text as before', style.FooterIsOn and style.FooterText.String.strip() == '1' and doc.Text.String == TEXT, style.FooterIsOn and style.FooterText.String)
    style.FooterIsOn = False


def date():
    put('')
    run('.uno:InsertDateField')
    press('Return')
    time.sleep(0.8)
    check('Date and Time: plain text', len(doc.Text.String) > 5 and not fields(), doc.Text.String)
    put('')
    run('.uno:InsertDateField')
    press('Down', 'alt+u', 'Return')
    time.sleep(0.8)
    check('with "Update automatically": a field', len(fields()) == 1 and not fields()[0].IsFixed, doc.Text.String)
    run('.uno:InsertDateField')
    press('alt+u', 'Escape')
    put('')


def chosen():
    return frame.Controller.Selection.getByIndex(0).String


def fill(find, change=None):
    press('alt+n', 'ctrl+a')
    write(find)
    if change is not None:
        press('alt+i', 'ctrl+a')
        write(change)


def find():
    put(TEXT)
    run(FIND)
    fill('one')
    got = []
    for _ in range(3):
        press('alt+f')
        time.sleep(0.5)
        got.append((chosen(), view.getPosition().Y))
    check('Find Next goes from place to place', [g[0] for g in got] == ['One', 'one', 'one'] and got[2][1] > got[1][1] and doc.Text.String == TEXT, got)
    press('alt+f')                                                          # "Word has finished searching the document."
    time.sleep(0.7)
    press('Return', 'Escape')
    check('the message and the window close, the document is as before', doc.Text.String == TEXT and not doc.UndoManager.getAllUndoActionTitles())


def replace():
    put(TEXT)
    run(REPLACE)
    fill('one', 'uno')
    press('alt+r')
    time.sleep(0.4)
    check('Replace first only finds', doc.Text.String == TEXT and chosen() == 'One', chosen())
    press('alt+r')
    time.sleep(0.6)
    check('then it changes this one and finds the next', doc.Text.String == TEXT.replace('One', 'uno') and chosen() == 'one', doc.Text.String)
    press('alt+a')
    time.sleep(1)
    press('Return', 'Escape')
    check('Replace All', doc.Text.String == TEXT.replace('One', 'uno').replace('one', 'uno'), doc.Text.String)
    n = len(doc.UndoManager.getAllUndoActionTitles())
    press('ctrl+z', 'ctrl+z')
    check('Undo takes both back', n == 2 and doc.Text.String == TEXT, (n, doc.Text.String))


def goto():
    put('a\nb\nc')
    c = doc.Text.createTextCursor()
    c.gotoEnd(False)
    c.BreakType = uno.Enum('com.sun.star.style.BreakType', 'PAGE_BEFORE')
    time.sleep(0.5)
    press('F5')
    time.sleep(1.5)
    write('2')
    press('Return')
    time.sleep(0.5)
    check('F5, 2, Enter: page 2', view.getPage() == 2, view.getPage())
    press('alt+s')
    time.sleep(0.5)
    check('Previous: page 1', view.getPage() == 1, view.getPage())
    press('Escape')


def parts():
    """the pieces of the first paragraph: text, size, weight, letters (0 plain, 1 capitals), colour"""
    e, out = next(iter(doc.Text)).createEnumeration(), []
    while e.hasMoreElements():
        p = e.nextElement()
        out.append((p.String, p.CharHeight, p.CharWeight, p.CharCaseMap, p.CharUnderline))
    return out


def undone(what, before, get, name):
    check('%s: one line in the Undo list' % what, doc.UndoManager.getAllUndoActionTitles() == (name,), doc.UndoManager.getAllUndoActionTitles())
    doc.UndoManager.undo()
    check('%s: Undo brings everything back' % what, get() == before, get())


def font():
    put(TEXT)
    view.goRight(3, True)
    was = parts()
    press('ctrl+d')
    time.sleep(1.5)
    press('alt+y')
    write('Bold')
    press('alt+s')
    write('20')
    press('alt+a', 'Return')
    time.sleep(1)
    check('Font: bold, 20 points, All caps for the marked word only', parts() == [('One', 20.0, 150.0, 1, 0), (' two three. one Two.', 12.0, 100.0, 0, 0)], parts())
    undone('Font', was, parts, 'Font')
    view.goRight(5, True)                                   # "One" is bold already: the box shows no style, and leaves what is not touched
    c = doc.Text.createTextCursor()
    c.goRight(3, True)
    c.CharWeight = 150.0
    run(FONT)
    press('alt+s')
    write('14')
    press('Return')
    time.sleep(1)
    check('Font: what differs in the selection and is not touched stays', [x[1:3] for x in parts()] == [(14.0, 150.0), (14.0, 100.0), (12.0, 100.0)], parts())
    put('')
    run(FONT)
    press('alt+y')
    write('Bold')
    press('Return')
    time.sleep(1)
    write('typed')
    check('Font: without a selection the next text has it', parts() == [('typed', 12.0, 150.0, 0, 0)], parts())


def look():
    p = [q for q in doc.Text]
    return [(q.ParaAdjust, q.ParaTopMargin, q.ParaFirstLineIndent, q.ParaLeftMargin, q.ParaLineSpacing.Height, q.ParaKeepTogether,
             [(x.Position, x.Alignment.value, x.FillChar.value) for x in q.ParaTabStops if x.Alignment.value != 'DEFAULT']) for q in p]


def paragraph():
    put(TEXT)
    was = look()
    run(PARA)
    press('alt+g', 'c', 'Tab')                              # Centered
    press('alt+b', 'ctrl+a')
    write('12')
    press('alt+s', 'h', 'Tab')                              # Hanging
    press('alt+n', 'd', 'Tab', 'alt+p', 'alt+x', 'Return')  # Double; the other page; Keep with next
    time.sleep(1)
    got = look()
    check('Paragraph: centered, 12 pt before, hanging 0.5", double, keep with next', got[0] == (3, 423, -1270, 1270, 200, True, []) and got[1:] == was[1:], got[0])
    undone('Paragraph', was, look, 'Paragraph')


def tabs():
    put(TEXT)
    was = look()
    press('alt+o', 't')
    time.sleep(1.5)
    write('1')
    press('alt+s')
    write('3')
    press('alt+d', 'alt+2', 'alt+s', 'Return')
    time.sleep(1)
    check('Format > Tabs: 1" left, 3" decimal with dots', look()[0][6] == [(2540, 'LEFT', ' '), (7620, 'DECIMAL', '.')] and look()[1:] == was[1:], look()[0])
    undone('Tabs', was, look, 'Tabs')
    run(PARA)
    press('alt+t')
    time.sleep(1)
    write('2')
    press('Return')
    time.sleep(1)
    check('Paragraph > Tabs: 2"', look()[0][6] == [(5080, 'LEFT', ' ')], look()[0])


SIDES = ('Width', 'Height', 'IsLandscape', 'LeftMargin', 'RightMargin', 'TopMargin', 'BottomMargin', 'GutterMargin')


def sheet(name='Standard'):
    st = doc.StyleFamilies.getByName('PageStyles').getByName(name)
    return tuple(round(getattr(st, k) / 25.4) for k in SIDES)       # hundredths of an inch


def page():
    put(TEXT)
    doc.Text.insertString(doc.Text.End, ' and more', False)
    was, first = sheet(), list(doc.UndoManager.getAllUndoActionTitles())
    run(PAGE)
    write('2')
    press('alt+f'); write('0.5')
    press('Return')
    time.sleep(1)
    check('Page Setup: top 2", left 0.5"', sheet() == was[:3] + (50, was[4], 200) + was[6:] and doc.Text.String == TEXT + ' and more', sheet())
    check('Page Setup: one line in the Undo list, the older ones stay', list(doc.UndoManager.getAllUndoActionTitles()) == ['Page Setup'] + first, doc.UndoManager.getAllUndoActionTitles())
    doc.UndoManager.undo()
    check('Page Setup: Undo brings everything back', sheet() == was, sheet())
    run(PAGE)
    press('alt+s', 'alt+r', 'a', 'alt+c', 'Return')
    time.sleep(1)
    check('A4, landscape: the margins go round with the paper', sheet() == (1169, 827, 0, 100, 100, 125, 125, 0) and doc.StyleFamilies.getByName('PageStyles').getByName('Standard').IsLandscape, sheet())
    doc.UndoManager.undo()
    doc.UndoManager.undo()
    check('Undo twice: the page and the text typed before', sheet() == was and doc.Text.String == TEXT, (sheet(), doc.Text.String))
    c = doc.Text.createTextCursor(); c.gotoStart(False); c.gotoNextParagraph(False)
    view.gotoRange(c, False)
    run(PAGE)
    press('alt+f'); write('3')
    press('alt+y', 't', 'Return')
    time.sleep(1.2)
    names = [p for p in (lambda e: [e.nextElement().PageDescName for _ in iter(e.hasMoreElements, False)])(doc.Text.createEnumeration()) if p]
    check('This point forward: a new section with its own margin', sheet() == was and bool(names) and sheet(names[-1])[3] == 300 and doc.Text.String.replace('\n\n', '\n') == TEXT.replace('\n\n', '\n'), (names, sheet(), doc.Text.String))
    put(TEXT)


def sort():
    s = doc.Sheets.getByIndex(0)
    data = (('Name', 'Sales', 'City'), ('bob', 7.0, 'Rome'), ('Ann', 12.0, 'Bern'), ('Cid', 7.0, 'Oslo'), ('Dee', 9.0, 'Bern'))
    at = [0]                                                # a new place each time: Excel remembers what was chosen for a list
    now = lambda: s.getCellRangeByName('B%d:D%d' % (at[0], at[0] + 4)).getDataArray()

    def new_list(whole=True):
        s.getCellRangeByName('A1:Z99').clearContents(1023)
        at[0] += 2
        s.getCellRangeByName('B%d:D%d' % (at[0], at[0] + 4)).setDataArray(data)
        doc.CurrentController.select(s.getCellRangeByName('C%d' % (at[0] + 2) if whole else 'B%d:B%d' % (at[0] + 1, at[0] + 4)))
        doc.UndoManager.clear()
        frame.ContainerWindow.setFocus(); time.sleep(0.4)
    new_list()
    run('.uno:DataSort'); press('alt+d', 'Escape'); time.sleep(0.5)
    check('Sort: Esc changes nothing', now() == data and not doc.UndoManager.getAllUndoActionTitles())
    run('.uno:DataSort'); press('Return'); time.sleep(1)
    check('Sort finds the list and its header row', now() == (data[0], data[2], data[1], data[3], data[4]), now())
    doc.UndoManager.undo()
    check('Sort: Undo', now() == data, now())
    new_list()
    run('.uno:DataSort')
    press('s', 'alt+d', 'Tab', 'c', 'Return'); time.sleep(1)      # Sales descending, then by City
    check('Sales descending, then by City', now() == (data[0], data[2], data[4], data[3], data[1]), now())
    new_list()
    run('.uno:DataSort'); press('alt+w', 'Return'); time.sleep(1)
    check('No header row: the first row is sorted, too', now()[0][0] == 'Ann' and now()[4][0] == 'Name', now())
    new_list(False)
    run('.uno:DataSort'); press('alt+c', 'Return'); time.sleep(1); press('Return'); time.sleep(1)
    check('Sort with a warning, only the selection', [r[0] for r in now()] == ['Name', 'Ann', 'bob', 'Cid', 'Dee'] and [r[1:] for r in now()] == [r[1:] for r in data], now())
    new_list(False)
    run('.uno:DataSort'); press('Return'); time.sleep(1); press('Return'); time.sleep(1)
    check('Sort with a warning, the selection grows', now() == (data[0], data[2], data[1], data[3], data[4]), now())
    new_list(False)
    run('.uno:DataSort'); press('Escape'); time.sleep(0.7)
    check('Sort with a warning: Esc changes nothing', now() == data)
    new_list()
    run('.uno:DataSort'); press('alt+o'); time.sleep(0.7); press('alt+l', 'Return'); time.sleep(0.5); press('Return'); time.sleep(1)
    check('Options: from left to right', now()[0] == ('City', 'Name', 'Sales'), now())


def closing():
    put('')
    doc.setModified(False)
    run(FIND)
    new('com.sun.star.frame.DispatchHelper').executeDispatch(frame, '.uno:CloseDoc', '', 0, ())
    time.sleep(2)
    import subprocess
    left = subprocess.run(['pgrep', '-f', 'office-options/[b]oxes.py'], capture_output=True, text=True).stdout.split()
    check('Find and Replace goes with its document', not left, left)


for s in steps:
    print('--', s, flush=True)
    globals()[s]()
print('FAILED %d' % bad if bad else 'all right')
sys.exit(bool(bad))
