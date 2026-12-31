#!/usr/bin/python3
"""Print Preview of Word and Excel 2000, and that PowerPoint has none; worked by keyboard and mouse (XTEST), every result asked from LibreOffice.
In a throw-away machine, as the user, with a new Office and nothing else on the screen, once for each program:
  paneless-office word --writer --norestore --accept='pipe,name=probe;urp'          (excel --calc, powerpoint --impress)
  preview.py [STEP ...]     one line for each check; exit code 1 if one failed; Word about a minute, Excel 40 seconds, PowerPoint 5
Steps: Word: enter glass help pages box ruler edit shrink full bars second leave    Excel: enter turn zoom margins setup breaks print empty second    PowerPoint: none closed
"""
import ctypes
import sys
import time

import uno
import unohelper
from com.sun.star.beans import PropertyValue
from com.sun.star.frame import XStatusListener

local = uno.getComponentContext()
r = local.ServiceManager.createInstanceWithContext('com.sun.star.bridge.UnoUrlResolver', local)
for _ in range(60):
    try:
        ctx = r.resolve('uno:pipe,name=probe;urp;StarOffice.ComponentContext')
        break
    except Exception:
        time.sleep(1)
new = lambda n: ctx.ServiceManager.createInstanceWithContext(n, ctx)
desk = new('com.sun.star.frame.Desktop')
frames = desk.Frames
windows = lambda: [f for f in (frames.getByIndex(i) for i in range(frames.Count)) if f.getController() and f.getController().getModel()]
frame = windows()[0]
doc, lm = frame.Controller.Model, frame.LayoutManager
app = next(a for a, s in (('word', 'text.TextDocument'), ('excel', 'sheet.SpreadsheetDocument'), ('powerpoint', 'presentation.PresentationDocument')) if doc.supportsService('com.sun.star.' + s))
ALL = {'word': ['enter', 'glass', 'help', 'pages', 'box', 'ruler', 'edit', 'shrink', 'full', 'bars', 'second', 'leave'],
       'excel': ['enter', 'turn', 'zoom', 'margins', 'setup', 'breaks', 'print', 'empty', 'second'], 'powerpoint': ['none', 'closed']}[app]
steps = sys.argv[1:] or ALL
bad = 0
X, T = ctypes.CDLL('libX11.so.6'), ctypes.CDLL('libXtst.so.6')
X.XOpenDisplay.restype = ctypes.c_void_p
X.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
X.XFlush.argtypes = [ctypes.c_void_p]
X.XStringToKeysym.restype = ctypes.c_ulong
X.XDisplayWidth.argtypes = [ctypes.c_void_p, ctypes.c_int]
T.XTestFakeKeyEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
T.XTestFakeButtonEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
T.XTestFakeMotionEvent.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_ulong]
D = X.XOpenDisplay(None)
K = 2 if X.XDisplayWidth(D, 0) > 2000 else 1     # the Pixelbook's screen: everything twice as large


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
        time.sleep(0.6)


def move(x, y):
    T.XTestFakeMotionEvent(D, -1, int(x * K), int(y * K), 0)
    X.XFlush(D)
    time.sleep(0.15)


def button(down, n=1):
    T.XTestFakeButtonEvent(D, n, down, 0)
    X.XFlush(D)
    time.sleep(0.1)


def click(x, y, wait=0.9):
    move(x, y)
    button(1)
    button(0)
    time.sleep(wait)


def check(what, good, more=''):
    global bad
    bad += not good
    print('%-4s %s%s' % ('ok' if good else 'FAIL', what, '' if good else '   ' + repr(more)), flush=True)


def focus():
    w, how = ctypes.c_ulong(), ctypes.c_int()
    X.XGetInputFocus(ctypes.c_void_p(D), ctypes.byref(w), ctypes.byref(how))
    return w.value


def moved(old, limit=5.0):
    """until another window has the keys"""
    end = time.time() + limit
    while time.time() < end and focus() in (0, 1, old):
        time.sleep(0.05)
    time.sleep(0.4)
    return focus() not in (0, 1, old)


def dispatch(cmd, f=None):
    new('com.sun.star.frame.DispatchHelper').executeDispatch(f or frame, cmd, '', 0, ())
    time.sleep(0.9)


class Ear(unohelper.Base, XStatusListener):
    on = now = None

    def statusChanged(self, ev):
        self.on, self.now = ev.IsEnabled, ev.State

    def disposing(self, _ev):
        pass


def state(cmd):
    """(possible, value); (None, None): nobody takes this command"""
    u = uno.createUnoStruct('com.sun.star.util.URL')
    u.Complete = cmd
    _, u = new('com.sun.star.util.URLTransformer').parseStrict(u)
    d = frame.queryDispatch(u, '', 0)
    if d is None:
        return None, None
    ear = Ear()
    d.addStatusListener(ear, u)
    time.sleep(0.2)
    d.removeStatusListener(ear, u)
    return ear.on, ear.now


def bars(f=None):
    m = (f or frame).LayoutManager
    return sorted(e.ResourceURL.rpartition('/')[2] for e in m.Elements if m.isElementVisible(e.ResourceURL) and e.ResourceURL.rpartition('/')[2] != 'statusbar')


def kept():
    """what the profile says about the toolbars"""
    s = new('com.sun.star.ui.WindowStateConfiguration').getByName({'word': 'com.sun.star.text.TextDocument', 'excel': 'com.sun.star.sheet.SpreadsheetDocument'}[app])
    out = {}
    for n in ('toolbar/standardbar', 'toolbar/textobjectbar', 'toolbar/formatobjectbar', 'menubar/menubar'):
        n = 'private:resource/' + n
        if s.hasByName(n):
            out[n] = {p.Name: p.Value for p in s.getByName(n)}.get('Visible')
    return out


# ---- Word

ROW = 51                                            # the middle of the toolbar: below the title and the menu bar of a maximised window
AT = {'print': 23, 'glass': 56, 'one': 81, 'many': 106, 'field': 145, 'arrow': 184, 'ruler': 213, 'shrink': 238, 'full': 271, 'close': 311, 'help': 357, 'more': 373}


def word_text():
    t = doc.Text
    t.String = ''
    c = t.createTextCursor()
    for i in range(160):
        t.insertString(c, 'Paragraph %d with some words so that the page has a text to show here and there.\r' % i, False)
    tb = doc.createInstance('com.sun.star.text.TextTable')
    tb.initialize(3, 3)
    c.gotoStart(False)
    for _ in range(3):
        c.gotoNextParagraph(False)
    t.insertTextContent(c, tb, False)
    v = frame.Controller.ViewCursor
    v.gotoStart(False)
    v.goRight(8, False)
    doc.UndoManager.clear()
    doc.setModified(False)
    time.sleep(1)


def view():
    c = frame.Controller
    v = c.ViewSettings
    return {n: getattr(v, n) for n in ('ZoomType', 'ZoomValue', 'ShowRulers', 'ShowHoriRuler', 'ShowVertRuler', 'ShowTableBoundaries', 'ShowNonprintingCharacters', 'ShowAnnotations',
                                       'ShowTextFieldBackground', 'ShowVertScrollBar', 'ShowOnlineLayout')}


zoom = lambda: frame.Controller.ViewSettings.ZoomValue
top = lambda: int(frame.Controller.ViewData.split(';')[4])
columns = lambda: next((p.Value for p in state('.uno:ViewLayout')[1] or () if p.Name == 'Columns'), None)
inside = lambda: '(Preview)' in frame.Title


def show():
    if not inside():
        press('ctrl+F2')
        time.sleep(0.6)


def enter_word():
    before, had = view(), bars()
    v = frame.Controller.ViewCursor
    press('ctrl+F2')
    time.sleep(0.5)
    check('Ctrl+F2: "Document1 (Preview) - Microsoft Word"', frame.Title == 'Document1 (Preview) - Microsoft Word', frame.Title)
    check('only the menu bar is left of the bars', bars() == ['menubar'], bars())
    check('both rulers', frame.Controller.ViewSettings.ShowRulers and frame.Controller.ViewSettings.ShowVertRuler)
    check('the whole page is seen', 30 < zoom() < 90, zoom())
    check('File > Print Preview is pressed in', state('.uno:PrintPreview') == (True, True), state('.uno:PrintPreview'))
    check('that alone changes nothing in the document', not doc.isModified())
    press('Escape')
    check('Esc: the title of before', frame.Title == 'Document1 - Microsoft Word', frame.Title)
    check('the view of before', view() == before, (before, view()))
    check('the toolbars of before', bars() == had, (had, bars()))
    c = doc.Text.createTextCursorByRange(v)
    c.gotoStart(True)
    check('the insertion point stands where it was', c.String == 'Paragrap', c.String)
    check('still not a changed document', not doc.isModified())
    show()
    click(AT['close'], ROW)
    check('the button Close', not inside() and view() == before and bars() == had, (frame.Title, view(), bars()))
    show()
    dispatch('.uno:PrintPreview')
    check('File > Print Preview again closes it', not inside() and bars() == had)


def glass():
    show()
    whole = zoom()
    click(640, 600)
    check('a click with the Magnifier: 100 %', zoom() == 100, zoom())
    check('at the place of the click', 3000 < top() < 9500, top())
    click(640, 400)
    check('another click: the whole page', zoom() == whole, zoom())
    press('Next')
    check('Page Down: the next page', 15800 < top() < 16500, top())
    time.sleep(1.5)
    check('and it stays there (the status bar does not bring the view back)', 15800 < top() < 16500, top())
    press('Prior')
    check('Page Up: back', top() < 300, top())
    old = before()
    click(60, 400)
    check('a click beside the page: the insertion point stays', before() == old, (len(old), len(before())))


def before():
    """the text in front of the insertion point"""
    v = frame.Controller.ViewCursor
    c = v.Text.createTextCursorByRange(v.Start)
    c.gotoStart(True)
    return c.String


def help():
    show()
    whole, old = zoom(), before()
    click(AT['help'], ROW)
    click(640, 400)
    check('Context Sensitive Help: the next click asks, it does not zoom', zoom() == whole and before() == old, zoom())
    click(AT['help'], ROW)
    click(AT['ruler'], ROW)
    check('a button is explained, not pressed', frame.Controller.ViewSettings.ShowRulers)
    press('Escape')
    check('Esc takes the note away, not the preview', inside())
    click(640, 400)
    check('and the Magnifier works again', zoom() == 100, zoom())
    click(640, 400)


def pages():
    show()
    click(AT['many'], ROW)
    click(140, 108)
    check('Multiple Pages, 2 x 2', columns() == 2 and 20 <= zoom() < 45, (columns(), zoom()))
    small = zoom()
    click(500, 300)
    check('the Magnifier from there', zoom() == 100, zoom())
    click(640, 400)
    check('and back to the same pages', zoom() == small and columns() == 2, (zoom(), columns()))
    move(AT['many'], ROW)
    button(1)
    for x, y in ((120, 80), (180, 100), (220, 130)):
        move(x, y)
    button(0)
    time.sleep(1)
    check('drawn with the button held: more columns than the list has', columns() >= 4, columns())
    click(AT['many'], ROW)
    press('Escape')
    check('Esc closes only the list', inside() and columns() >= 4)
    click(AT['one'], ROW)
    check('One Page', columns() == 1 and 30 < zoom() < 90, (columns(), zoom()))


def box():
    show()
    click(AT['arrow'], ROW)
    click(150, 109)
    check('75% from the list', zoom() == 100 or zoom() == 75, zoom())
    click(AT['field'], ROW)
    press('ctrl+a')
    for c in '42':
        key(c)
    press('Return')
    check('42 typed', zoom() == 42, zoom())
    click(AT['one'], ROW)


def ruler():
    show()
    v = frame.Controller.ViewSettings
    click(AT['ruler'], ROW)
    check('View Ruler: both are gone', not v.ShowRulers)
    click(AT['ruler'], ROW)
    check('and there again', v.ShowRulers and v.ShowVertRuler and v.ShowHoriRuler)


def edit():
    show()
    click(AT['glass'], ROW)
    whole = zoom()
    click(700, 141)
    check('Magnifier off: a click is a click into the text', zoom() == whole, zoom())
    press('Home')
    for c in 'abc':
        key(c)
    time.sleep(0.5)
    check('the text can be typed', doc.Text.String.startswith('abcParagraph 0'), doc.Text.String[:20])
    click(490, 200)
    check('a click into a table brings no toolbars', bars() == ['menubar'], bars())
    click(AT['glass'], ROW)
    press('Escape')
    check('after Close the text stays changed', doc.isModified() and doc.Text.String.startswith('abc'))
    dispatch('.uno:Undo')
    check('and can be undone', doc.Text.String.startswith('Paragraph 0'), doc.Text.String[:20])


def shrink():
    show()
    c = frame.Controller
    n, size = c.PageCount, doc.StyleFamilies.getByName('ParagraphStyles').getByName('Standard').CharHeight
    click(AT['shrink'], ROW, 4)
    check('Shrink to Fit: one page less', c.PageCount == n - 1, (n, c.PageCount))
    check('one line in the Undo list', doc.UndoManager.getAllUndoActionTitles()[:1] == ('Shrink to Fit',), doc.UndoManager.getAllUndoActionTitles()[:2])
    dispatch('.uno:Undo')
    time.sleep(1)
    check('undone', c.PageCount == n and doc.StyleFamilies.getByName('ParagraphStyles').getByName('Standard').CharHeight == size, c.PageCount)


def full():
    show()
    was = zoom()
    click(AT['full'], ROW, 2.5)
    check('Full Screen: no bars, no rulers', bars() == [] and not lm.isElementVisible('private:resource/statusbar/statusbar') and not frame.Controller.ViewSettings.ShowRulers, bars())
    check('a larger page', zoom() > was, zoom())
    press('Escape')
    time.sleep(1.5)
    check('Esc: the preview as before', inside() and bars() == ['menubar'] and lm.isElementVisible('private:resource/statusbar/statusbar') and zoom() == was, (bars(), zoom(), was))


def bars_():
    had = kept()
    show()
    check('the profile is not told', kept() == had, kept())
    lm.createElement('private:resource/toolbar/textobjectbar')
    lm.showElement('private:resource/toolbar/textobjectbar')
    time.sleep(1)
    check('a toolbar that is asked for (View > Toolbars) stays', bars() == ['menubar', 'textobjectbar'], bars())
    press('Escape')
    check('after Close both are there', {'standardbar', 'textobjectbar'} <= set(bars()), bars())


def second():
    if app == 'word':
        show()
    else:
        dispatch('.uno:PrintPreview')
    old = len(windows())
    other = desk.loadComponentFromURL('private:factory/' + {'word': 'swriter', 'excel': 'scalc'}[app], '_blank', 0, ())
    time.sleep(3)
    f = other.CurrentController.Frame
    want = {'standardbar', 'menubar', 'textobjectbar' if app == 'word' else 'formatobjectbar'}
    check('a second window has its bars', want <= set(bars(f)), bars(f))
    if app == 'word':
        check('and its own size', other.CurrentController.ViewSettings.ZoomValue == 100, other.CurrentController.ViewSettings.ZoomValue)
    other.close(True)
    time.sleep(1.5)
    check('the preview is still there', (inside() if app == 'word' else preview()) and len(windows()) == old)
    frame.ContainerWindow.toFront()
    time.sleep(0.5)
    dispatch('.uno:ClosePreview')
    check('and closes', want <= set(bars()), bars())


def leave():
    show()
    dispatch('.uno:BrowseView')
    check('View > Web Layout ends the preview', not inside() and frame.Controller.ViewSettings.ShowOnlineLayout and 'standardbar' in bars(), (frame.Title, bars()))
    dispatch('.uno:PrintLayout')
    check('back in Print Layout', not frame.Controller.ViewSettings.ShowOnlineLayout)


# ---- Excel

preview = lambda: not hasattr(frame.Controller, 'ActiveSheet')
page = lambda: state('.uno:StatusDocPos')[1]


def excel_table():
    s = doc.Sheets.getByIndex(0)
    for i in range(130):
        for j in range(4):
            s.getCellByPosition(j, i).setValue(i * j)
    frame.Controller.setActiveSheet(s)
    frame.Controller.select(s.getCellRangeByName('C7'))
    time.sleep(0.5)


def view_xl():
    if not preview():
        dispatch('.uno:PrintPreview')
        time.sleep(0.5)


def enter_excel():
    had = bars()
    view_xl()
    check('File > Print Preview', preview())
    check('no menu bar and no toolbar', bars() == [], bars())
    check('page 1 of 3', page() == 'Page 1 / 3', page())
    check('Previous is greyed, Next is not', (state('.uno:PreviousPage')[0], state('.uno:NextPage')[0]) == (False, True))
    press('Escape')
    check('Esc: the sheet and its bars', not preview() and bars() == had, (had, bars()))
    check('the same cell', frame.Controller.getSelection().AbsoluteName.endswith('$C$7'))
    check('unsaved changes are kept', doc.isModified())
    view_xl()
    press('c')
    check('C: Close', not preview() and bars() == had)


def turn():
    view_xl()
    press('n')
    check('N: Next', page().startswith('Page 2'), page())
    press('alt+n')
    check('Alt+N, too; the last page: Next is greyed', page().startswith('Page 3') and not state('.uno:NextPage')[0], page())
    press('p')
    check('P: Previous', page().startswith('Page 2'), page())
    press('Prior')
    check('Page Up', page().startswith('Page 1'), page())
    press('Down')
    check('an arrow', page().startswith('Page 2'), page())
    press('End')
    check('End', page().startswith('Page 3'), page())
    press('Home')
    check('Home', page().startswith('Page 1'), page())
    click(28, 32)
    check('a click on Next', page().startswith('Page 2'), page())


def size():
    v = state('.uno:Zoom')[1]
    return next((p.Value for p in v or () if p.Name == 'Value'), None)


def zoom_():
    view_xl()
    was = size()
    press('z')
    check('Z: 100 %', size() == 100, size())
    press('z')
    check('Z: the whole page', size() == was, (was, size()))
    click(640, 300)
    check('a click on the page, too', size() == 100, size())
    click(640, 300)
    check('and back', size() == was, (was, size()))


def margins():
    view_xl()
    was = state('.uno:Margins')[1]
    press('m')
    check('M: Margins', state('.uno:Margins')[1] != was or was is None, state('.uno:Margins'))
    d = frame.Controller.Model
    style = d.StyleFamilies.getByName('PageStyles').getByName(d.Sheets.getByIndex(0).PageStyle)
    zoom = size()
    part = zoom / 100 * 96 / 2540
    wide = X.XDisplayWidth(D, 0) / K
    left, old = wide / 2 - style.Width * part / 2, style.LeftMargin
    for off in range(0, 24, 3):                            # LibreOffice draws a page a little narrower than its zoom says
        at = left + off + old * part
        move(at, 400)
        button(1)
        for i in range(1, 8):
            move(at + i * 10, 400)
        button(0)
        time.sleep(0.6)
        if style.LeftMargin != old:
            break
    check('the line of the left margin can be dragged', abs(style.LeftMargin - old - 70 / part) < 250, (old, style.LeftMargin))
    check('and that is no click for Zoom', size() == zoom, size())
    style.LeftMargin = old
    press('m')


def setup():
    view_xl()
    old = focus()
    press('s')
    check('S: Page Setup opens', moved(old))
    old = focus()
    press('Escape')
    moved(old)
    check('and the preview stays', preview() and bars() == [], bars())


def breaks():
    view_xl()
    press('v')
    time.sleep(0.8)
    check('V: Page Break Preview', not preview() and state('.uno:PagebreakMode')[1] is True, state('.uno:PagebreakMode'))
    view_xl()
    press('v')
    time.sleep(0.8)
    check('V again (Normal View): the normal view', not preview() and state('.uno:PagebreakMode')[1] is False, state('.uno:PagebreakMode'))


def print_():
    view_xl()
    old = focus()
    press('t')
    check('T: the Print window', moved(old))
    old = focus()
    press('Escape')
    moved(old)
    time.sleep(0.5)
    check('Cancel leads to the sheet', not preview() and 'standardbar' in bars(), bars())


def empty():
    if preview():
        press('Escape')
    doc.Sheets.insertNewByName('Nothing', doc.Sheets.Count)
    frame.Controller.setActiveSheet(doc.Sheets.getByName('Nothing'))
    old = focus()
    dispatch('.uno:PrintPreview')
    check('an empty sheet: "did not find anything to print"', moved(old))
    old = focus()
    press('Return')
    moved(old)
    check('and no preview', not preview() and 'standardbar' in bars(), bars())
    frame.Controller.setActiveSheet(doc.Sheets.getByIndex(0))


# ---- PowerPoint

def walk(box):
    names = []
    for i in range(box.Count):
        p = {x.Name: x.Value for x in box.getByIndex(i)}
        names.append(p.get('CommandURL', ''))
        if p.get('ItemDescriptorContainer') is not None:
            names += walk(p['ItemDescriptorContainer'])
    return names


def none():
    check('the command does not exist', state('.uno:PrintPreview')[0] in (None, False), state('.uno:PrintPreview'))
    c = frame.Controller
    old = bars(), c.CurrentPage.Name
    for k in ('ctrl+F2', 'ctrl+shift+o'):
        press(k)
        time.sleep(0.5)
        check(k + ' does nothing', frame.Controller == c and (bars(), c.CurrentPage.Name) == old, bars())
        press('Escape')
    m = new('com.sun.star.ui.ModuleUIConfigurationManagerSupplier').getUIConfigurationManager('com.sun.star.presentation.PresentationDocument')
    names = walk(m.getSettings('private:resource/menubar/menubar', False)) + walk(m.getSettings('private:resource/toolbar/standardbar', False))
    check('neither the menu nor the Standard toolbar offers it', len(names) > 50 and not [n for n in names if 'PrintPreview' in n], [n for n in names if 'PrintPreview' in n])


def closed():
    """the window without a presentation; the last step, for it closes the one that is open"""
    press('ctrl+F4')
    time.sleep(2)
    lm = desk.Frames.getByIndex(0).LayoutManager
    names = []
    for bar in ('menubar/menubar', 'toolbar/standardbar'):
        names += walk(lm.getElement('private:resource/' + bar).getSettings(False))
    check('nor does the window without a presentation', '.uno:Print' in names and '.uno:PrintPreview' not in names, names)


frame.ContainerWindow.toFront()
frame.ContainerWindow.IsMaximized = True              # every place below is that of a maximised window
time.sleep(1.5)
if app == 'word':
    word_text()
elif app == 'excel':
    excel_table()
for s in steps:
    try:
        globals()[{'enter': 'enter_' + app, 'bars': 'bars_', 'zoom': 'zoom_', 'print': 'print_'}.get(s, s)]()
    except Exception as e:
        check(s, False, '%s %s, line %s' % (type(e).__name__, e, e.__traceback__.tb_next.tb_lineno))
if app == 'word' and inside() or app == 'excel' and preview():
    dispatch('.uno:ClosePreview')
sys.exit(1 if bad else 0)
