#!/usr/bin/python3
"""Excel's own boxes over a workbook, worked by the keyboard and the mouse (XTEST), every result asked from the document.  In a throw-away machine, as the user,
with a new Excel and nothing else on the screen:
  paneless-office excel --calc --norestore --accept='pipe,name=probe;urp'
  excel-boxes.py [STEP ...]          one line for each check; exit code 1 if one failed
Steps: see STEPS at the end; without one all of them, about seven minutes (each step begins with a table of its own, so they can be shared out to several machines).  "cancel": Esc leaves the workbook alone in every box
"""
import ctypes
import sys
import time

import uno
from com.sun.star.awt import Rectangle
from com.sun.star.beans import PropertyValue
from com.sun.star.table import CellAddress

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
doc, ctrl = frame.Controller.Model, frame.Controller
bad = 0
sh = doc.Sheets.getByIndex(0)

X, T = ctypes.CDLL('libX11.so.6'), ctypes.CDLL('libXtst.so.6')
X.XOpenDisplay.restype = ctypes.c_void_p
X.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
X.XFlush.argtypes = [ctypes.c_void_p]
X.XStringToKeysym.restype = ctypes.c_ulong
T.XTestFakeKeyEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
T.XTestFakeMotionEvent.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_ulong]
T.XTestFakeButtonEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
D = X.XOpenDisplay(None)
X.XDisplayWidth.argtypes = [ctypes.c_void_p, ctypes.c_int]
K = 2 if X.XDisplayWidth(D, 0) > 2000 else 1     # the Pixelbook's screen: everything twice as large (places are counted at 1x) and drawn more slowly
_sleep = time.sleep
time.sleep = lambda s: _sleep(s * K)
SHIFTED = {'$': 'dollar', '!': 'exclam', ':': 'colon', '(': 'parenleft', ')': 'parenright', '*': 'asterisk', '+': 'plus', '"': 'quotedbl', '<': 'less', '>': 'greater', '?': 'question', '_': 'underscore'}
NAMES = {' ': 'space', '-': 'minus', '.': 'period', ',': 'comma', '=': 'equal', ';': 'semicolon', '/': 'slash', "'": 'apostrophe'}


def key(name, down=None):
    c = X.XKeysymToKeycode(D, X.XStringToKeysym(name.encode()))
    for d in ((1, 0) if down is None else (down,)):
        T.XTestFakeKeyEvent(D, c, d, 0)
    X.XFlush(D)
    time.sleep(0.03)


def press(*combos):
    for combo in combos:
        *mods, last = combo.split('+')
        mods = [{'ctrl': 'Control_L', 'alt': 'Alt_L', 'shift': 'Shift_L'}[m] for m in mods]
        for m in mods:
            key(m, 1)
        key(last)
        for m in mods[::-1]:
            key(m, 0)
        time.sleep(0.2)


def write(text):
    for c in text:
        up = c.isupper() or c in SHIFTED
        if up:
            key('Shift_L', 1)
        key(SHIFTED.get(c) or NAMES.get(c, c))
        if up:
            key('Shift_L', 0)
    time.sleep(0.2)


def place(cell):
    """the middle of a cell on the screen"""
    scale = 1
    grid = max((w.getPosSize() for w in frame.ComponentWindow.getWindows() if hasattr(w, 'getWindows')), key=lambda q: q.Height)
    top, low = frame.ContainerWindow.getPosSize(), frame.ComponentWindow.getPosSize()
    a = sh.getCellRangeByName(cell)
    y0 = origin()[1] + low.Y + grid.Y + 16
    x = origin()[0] + 33 + (a.Position.X + a.Size.Width // 2) * 96 / 2540
    y = y0 + (a.Position.Y + a.Size.Height // 2) * 96 / 2540
    return int(x * scale), int(y * scale)


def origin():
    import re
    import subprocess
    global _origin
    if _origin is None:
        i = re.search(r'0x[0-9a-f]+', subprocess.run(['xprop', '-root', '_NET_ACTIVE_WINDOW'], capture_output=True, text=True).stdout)[0]
        o = subprocess.run(['xwininfo', '-id', i], capture_output=True, text=True).stdout
        g = lambda t: int(re.search(t + r':\s*(-?\d+)', o)[1])
        _origin = g('Absolute upper-left X') / K, (g('Absolute upper-left Y') + g('Height')) / K - frame.ContainerWindow.getPosSize().Height
    return _origin


_origin = None


def mouse(x, y):
    T.XTestFakeMotionEvent(D, -1, int(x * K), int(y * K), 0)
    X.XFlush(D)
    time.sleep(.08)


def button(down):
    T.XTestFakeButtonEvent(D, 1, down, 0)
    X.XFlush(D)
    time.sleep(.08)


def drag(a, b=None):
    mouse(*place(a))
    button(1)
    if b:
        (x, y), (x2, y2) = place(a), place(b)
        mouse((x + x2) // 2, (y + y2) // 2)
        mouse(x2, y2)
    button(0)
    time.sleep(.4)


def check(what, good, more=''):
    global bad
    bad += not good
    print('%-4s %s%s' % ('ok' if good else 'FAIL', what, '' if good else '   ' + repr(more)), flush=True)


def run(cmd, **k):
    new('com.sun.star.frame.DispatchHelper').executeDispatch(frame, cmd, '', 0, tuple(PropertyValue(n, 0, v, 0) for n, v in k.items()))
    time.sleep(1.1)


def cell(a):
    return sh.getCellRangeByName(a).getCellByPosition(0, 0)


def data(a):
    return tuple(tuple(x) for x in sh.getCellRangeByName(a).getDataArray())


def select(a):
    ctrl.select(sh.getCellRangeByName(a))
    time.sleep(.15)


def chosen():
    s = doc.CurrentSelection
    return s.AbsoluteName.replace('$', '') if hasattr(s, 'AbsoluteName') else s.RangeAddressesAsString.replace('$', '')


def undo_title():
    t = doc.UndoManager.getAllUndoActionTitles()
    return t[0] if t else ''


LIST = (('Region', 'Name', 'Sales'), ('East', 'Ann', 10.0), ('East', 'Bob', 20.0), ('West', 'Cid', 30.0), ('West', 'Dan', 40.0))


def fresh(rows=LIST, at='A1'):
    """the workbook anew"""
    global sh
    while doc.Sheets.Count > 1:
        doc.Sheets.removeByName(doc.Sheets.getByIndex(doc.Sheets.Count - 1).Name)
    sh = doc.Sheets.getByIndex(0)
    if sh.isProtected():
        sh.unprotect('')
    sh.Name = 'Sheet1'
    doc.Sheets.insertNewByName('Sheet2', 1)
    for n in list(doc.DatabaseRanges.ElementNames):
        doc.DatabaseRanges.removeByName(n)
    sh.Rows.IsVisible = True
    sh.clearOutline()
    sh.getCellRangeByName('A1:Z200').clearContents(1023)
    for n in list(doc.NamedRanges.ElementNames):
        doc.NamedRanges.removeByName(n)
    if rows:
        a = cell(at).CellAddress
        sh.getCellRangeByPosition(a.Column, a.Row, a.Column + len(rows[0]) - 1, a.Row + len(rows) - 1).setDataArray(rows)
    sh.Columns.Width = 1693
    ctrl.setActiveSheet(sh)
    select('A1')
    doc.UndoManager.clear()
    frame.ContainerWindow.setFocus()
    time.sleep(.3)
    origin()


def undone(what, a, was, steps=1):
    n = len(doc.UndoManager.getAllUndoActionTitles())
    if n != steps:
        check(what + ': one Undo step', False, doc.UndoManager.getAllUndoActionTitles())
    for _ in range(n):
        doc.UndoManager.undo()
    check(what + ': Undo', data(a) == was, data(a))


def reopened(look):
    """what look(document) says about the workbook after it was saved as .xls and opened again"""
    f = 'file:///tmp/excel-boxes.xls'
    doc.storeToURL(f, (PropertyValue('FilterName', 0, 'MS Excel 97', 0),))
    d = new('com.sun.star.frame.Desktop').loadComponentFromURL(f, '_blank', 0, (PropertyValue('Hidden', 0, True, 0),))
    try:
        return look(d)
    finally:
        d.close(True)


def function():
    fresh()
    select('J10')
    press('shift+F3')
    time.sleep(1)
    press('Return')
    time.sleep(1.2)
    drag('J2', 'J3')
    press('ctrl+a')
    write('C2:C5')
    press('Tab')
    write('5')
    time.sleep(.5)
    press('Return')
    time.sleep(1)
    check('Paste Function and the palette: SUM', cell('J10').Formula == '=SUM(C2:C5;5)' and cell('J10').Value == 105, (cell('J10').Formula, cell('J10').String, undo_title()))
    undone('Paste Function', 'J10:J10', (('',),))
    select('J10')
    run('.uno:FunctionDialog')
    press('Return')
    time.sleep(1.2)
    drag('J2', 'J4')
    press('Return')
    time.sleep(1)
    check('the palette takes cells from the sheet', cell('J10').Formula == '=SUM(J2:J4)', cell('J10').Formula)
    cell('J10').Formula = '=IF(C2>5;"yes";"no")'
    select('J10')
    run('.uno:FunctionDialog')
    press('Tab', 'Tab', 'ctrl+a')
    write('0')
    press('Return')
    time.sleep(1)
    check('the palette changes the function of a cell', cell('J10').Formula == '=IF(C2>5;"yes";0)', cell('J10').Formula)


def paste():
    fresh()
    cell('C2').CharWeight = 150.0
    cell('E1').Formula = '=C2*2'
    sh.getCellRangeByName('G1:G2').setDataArray(((1.0,), (2.0,)))
    select('C2:C3')
    run('.uno:Copy')
    select('G1')
    doc.UndoManager.clear()
    run('.uno:PasteSpecial')
    press('alt+v', 'alt+d', 'Return')
    time.sleep(1)
    check('Paste Special: values, Add', data('G1:G2') == ((11.0,), (22.0,)) and cell('G1').CharWeight == 100, (data('G1:G2'), cell('G1').CharWeight))
    undone('Paste Special', 'G1:G2', ((1.0,), (2.0,)))
    select('G4')
    run('.uno:PasteSpecial')
    press('alt+e', 'Return')
    time.sleep(1)
    check('Paste Special: Transpose', data('G4:H4') == ((10.0, 20.0),) and cell('G4').CharWeight == 150, data('G4:H4'))
    select('J1')
    run('.uno:PasteSpecial')
    press('alt+l')
    time.sleep(1)
    check('Paste Special: Paste Link', 'C' in cell('J1').Formula and cell('J1').Value == 10, cell('J1').Formula)
    sh.Columns.getByName('C').Width = 4000
    select('H1')
    run('.uno:PasteSpecial')
    press('alt+w', 'Return')
    time.sleep(1)
    check('Paste Special: Column widths', abs(sh.Columns.getByName('H').Width - 4000) < 20 and data('H1:H1') == (('',),), sh.Columns.getByName('H').Width)
    sh.Columns.Width = 1693


def insert_delete():
    fresh()
    select('A2')
    press('ctrl+shift+equal')
    time.sleep(1)
    press('alt+i', 'Return')
    time.sleep(.8)
    check('Insert: Shift cells right', data('A2:D2') == (('', 'East', 'Ann', 10.0),), data('A2:D2'))
    undone('Insert', 'A1:C5', LIST)
    select('B2')
    press('ctrl+minus')
    time.sleep(1)
    press('alt+u', 'Return')
    time.sleep(.8)
    check('Delete: Shift cells up', data('B1:B5') == (('Name',), ('Bob',), ('Cid',), ('Dan',), ('',)), data('B1:B5'))
    undone('Delete', 'A1:C5', LIST)
    select('A3:XFD3')
    run('.uno:DeleteCell')
    check('Delete: a whole row goes without a question', data('A3:C3') == (LIST[3],), data('A3:C3'))
    undone('Delete a row', 'A1:C5', LIST)
    select('A1:B2')
    cell('A1').CharWeight = 150.0
    doc.UndoManager.clear()
    press('alt+e', 'a', 'a')
    time.sleep(.6)
    check('Clear > All acts at once', data('A1:B2') == (('', ''), ('', '')) and cell('A1').CharWeight == 100, (data('A1:B2'), cell('A1').CharWeight))
    undone('Clear', 'A1:C5', LIST)
    names = doc.Sheets.ElementNames
    press('alt+i', 'w')
    time.sleep(.8)
    n = doc.Sheets.ElementNames
    check('Insert > Worksheet acts at once, columns as Excel has them', len(n) == len(names) + 1 and n[1:] == names and doc.Sheets.getByIndex(0).Columns.Width in range(1680, 1700), (n, doc.Sheets.getByIndex(0).Columns.Width))
    doc.UndoManager.undo()
    check('Insert > Worksheet: Undo', doc.Sheets.ElementNames == names, doc.Sheets.ElementNames)


def goto():
    fresh()
    doc.NamedRanges.addNewByName('Sales', '$Sheet1.$C$2:$C$5', CellAddress(0, 0, 0), 0)
    press('F5')
    time.sleep(1)
    write('B3:C4')
    press('Return')
    time.sleep(.6)
    check('Go To: F5, a reference', chosen() == 'Sheet1.B3:C4', chosen())
    press('ctrl+g')
    time.sleep(1)
    write('Sales')
    press('Return')
    time.sleep(.6)
    check('Go To: Ctrl+G, a name', chosen() == 'Sheet1.C2:C5', chosen())
    cell('E1').Formula = '=C2*2'
    cell('E2').Formula = '=1/0'
    for k, want in (('alt+o', 'A1:C5'), ('alt+s', 'E5'), ('alt+k', 'D')):
        select('A1')
        run('.uno:FocusCellAddress')
        press('alt+s')
        time.sleep(.5)
        press(k, 'Return')
        time.sleep(.6)
        check('Go To Special: ' + {'alt+o': 'Constants', 'alt+s': 'Last cell', 'alt+k': 'Blanks'}[k], want in chosen(), chosen())
    select('A1')
    run('.uno:FocusCellAddress')
    press('alt+s')
    time.sleep(.5)
    press('alt+f', 'alt+u', 'alt+x', 'alt+g', 'Return')
    time.sleep(.6)
    check('Go To Special: Formulas with errors', chosen() == 'Sheet1.E2', chosen())


def find():
    fresh()
    press('ctrl+f')
    time.sleep(1.2)
    write('West')
    press('Return')
    time.sleep(.5)
    a = chosen()
    press('Return')
    time.sleep(.5)
    b = chosen()
    press('Escape')
    check('Find: Find Next twice', (a, b) == ('Sheet1.A4', 'Sheet1.A5'), (a, b))
    select('A1')
    doc.UndoManager.clear()
    press('ctrl+h')
    time.sleep(1.2)
    press('ctrl+a')
    write('East')
    press('Tab')
    press('ctrl+a')
    write('North')
    press('alt+a')
    time.sleep(1)
    check('Replace: Replace All', data('A2:A5') == (('North',), ('North',), ('West',), ('West',)), data('A2:A5'))
    press('Escape')
    undone('Replace', 'A1:C5', LIST)


def series():
    fresh(((2.0, 1.0), ('', 3.0), ('', 4.0), ('', '')))
    select('A1:A4')
    press('alt+e', 'i', 's')
    time.sleep(1.2)
    press('alt+g', 'alt+s', 'ctrl+a')
    write('3')
    press('Return')
    time.sleep(.6)
    check('Series: Growth', data('A1:A4') == ((2.0,), (6.0,), (18.0,), (54.0,)), data('A1:A4'))
    undone('Series', 'A1:A4', ((2.0,), ('',), ('',), ('',)))
    select('A1')
    run('.uno:FillSeries')
    press('alt+r', 'alt+o')
    write('6')
    press('Return')
    time.sleep(.6)
    check('Series: from one cell to a stop value', data('A1:F1') == ((2.0, 3.0, 4.0, 5.0, 6.0, ''),), data('A1:F1'))
    doc.UndoManager.undo()
    select('B1:B4')
    run('.uno:FillSeries')
    press('alt+t', 'Return')
    time.sleep(.6)
    v = [round(x[0], 3) for x in data('B1:B4')]
    check('Series: Trend', v == [1.167, 2.667, 4.167, 5.667], v)


def names():
    fresh()
    select('C2:C5')
    press('ctrl+F3')
    time.sleep(1.2)
    press('ctrl+a')
    write('Money')
    press('Return')
    time.sleep(.6)
    n = doc.NamedRanges
    check('Define Name', n.hasByName('Money') and n.getByName('Money').Content == '$Sheet1.$C$2:$C$5', n.ElementNames)
    doc.UndoManager.undo()
    check('Define Name: Undo', not n.hasByName('Money'), n.ElementNames)
    select('A1:C5')
    press('ctrl+shift+F3')
    time.sleep(1.2)
    press('Return')
    time.sleep(.6)
    check('Create Names: top row and left column', n.hasByName('Sales') and n.getByName('Sales').Content.endswith('$C$2:$C$5'), [(x, n.getByName(x).Content) for x in n.ElementNames])
    cell('E1').Formula = '=SUM(C2:C5)'
    select('E1')
    run('.uno:ApplyNames')
    press('Return')
    time.sleep(.8)
    check('Apply Names', cell('E1').Formula == '=SUM(Sales)', cell('E1').Formula)
    select('H1')
    press('F3')
    time.sleep(1.2)
    press('alt+l')
    time.sleep(.6)
    check('Paste Name: Paste List', any(x[0] == 'Sales' for x in data('H1:I6')), data('H1:I6'))


def conditions():
    fresh()
    select('C2:C5')
    press('alt+o', 'd')
    time.sleep(1.2)
    press('Tab')
    write('g')
    time.sleep(.4)
    press('Tab')
    write('15')
    press('alt+f')
    time.sleep(.8)
    press('alt+o')
    write('b')
    press('Return')
    time.sleep(.5)
    press('Return')
    time.sleep(.8)
    f = sh.ConditionalFormats.getConditionalFormats()
    e = f[0].getByIndex(0) if f else None
    st = doc.StyleFamilies.getByName('CellStyles')
    check('Conditional Formatting: greater than 15, bold', e is not None and (e.Operator, e.Formula1) == (2, '15') and st.getByName(e.StyleName).CharWeight == 150, (len(f), e and (e.Operator, e.Formula1, e.StyleName)))
    select('C2:C5')
    run('.uno:ConditionalFormatDialog')
    press('alt+d')
    time.sleep(.5)
    press('alt+1', 'Return')
    time.sleep(.4)
    press('Return')
    time.sleep(.8)
    check('Conditional Formatting: Delete', not sh.ConditionalFormats.getConditionalFormats(), len(sh.ConditionalFormats.getConditionalFormats()))
    doc.UndoManager.undo()
    check('Conditional Formatting: Undo', len(sh.ConditionalFormats.getConditionalFormats()) == 1)

    def look(d):
        e = d.Sheets.getByIndex(0).ConditionalFormats.getConditionalFormats()[0].getByIndex(0)
        return e.Operator, e.Formula1, d.StyleFamilies.getByName('CellStyles').getByName(e.StyleName).CharWeight
    check('Conditional Formatting: kept in an .xls file', reopened(look) == (2, '15', 150), reopened(look))


def validation():
    fresh()
    select('C2:C5')
    press('alt+d', 'l')
    time.sleep(1.2)
    write('w')
    press('alt+m')
    write('1')
    press('alt+x')
    write('99')
    press('ctrl+Tab', 'alt+t')
    write('Sales')
    press('alt+i')
    write('a number')
    press('ctrl+Tab')
    press('Return')
    time.sleep(.8)
    v = sh.getCellRangeByName('C2:C5').Validation
    got = (v.Type.value, v.getOperator().value, v.getFormula1(), v.getFormula2(), v.InputTitle, v.InputMessage, v.ErrorAlertStyle.value)
    check('Validation', got == ('WHOLE', 'BETWEEN', '1', '99', 'Sales', 'a number', 'STOP'), got)
    doc.UndoManager.undo()
    check('Validation: Undo', sh.getCellRangeByName('C2:C5').Validation.Type.value == 'ANY')
    select('E1')
    run('.uno:Validation')
    write('l')
    press('alt+s')
    write('red,green')
    press('Return')
    time.sleep(.8)
    v = cell('E1').Validation
    check('Validation: List', (v.Type.value, v.getFormula1()) == ('LIST', '"red";"green"'), (v.Type.value, v.getFormula1()))
    got = reopened(lambda d: (lambda v: (v.Type.value, v.getFormula1().replace(' ', '')))(d.Sheets.getByIndex(0).getCellRangeByName('E1').Validation))
    check('Validation: kept in an .xls file', got == ('LIST', '"red";"green"'), got)


def active():
    import re
    import subprocess
    i = re.search(r'0x[0-9a-f]+', subprocess.run(['xprop', '-root', '_NET_ACTIVE_WINDOW'], capture_output=True, text=True).stdout)
    return subprocess.run(['xprop', '-id', i[0], 'WM_NAME'], capture_output=True, text=True).stdout.partition('=')[2].strip(' "\n') if i else ''


def opened(cmd):
    """run, and up to eight seconds more on a busy machine until another window is there: its title"""
    was = active()
    run(cmd)
    for _ in range(40):
        if active() not in ('', was):
            break
        time.sleep(.2)
    time.sleep(.2)
    return active()


def visible():
    return [i for i in range(1, 6) if sh.Rows.getByIndex(i - 1).IsVisible]


def filters():
    fresh()
    sh.getCellRangeByName('F1:F2').setDataArray((('Region',), ('West',)))
    select('A2')
    press('alt+d', 'f', 'a')
    time.sleep(1.2)
    press('alt+c')
    write('F1:F2')
    press('Return')
    time.sleep(.8)
    check('Advanced Filter in place', visible() == [1, 4, 5], visible())
    doc.UndoManager.undo()
    select('A2')
    run('.uno:DataFilterSpecialFilter')
    press('alt+o', 'alt+c', 'ctrl+a')
    write('F1:F2')
    press('alt+t')
    write('H1')
    press('Return')
    time.sleep(.8)
    check('Advanced Filter to another place', data('H1:J3') == (LIST[0], LIST[3], LIST[4]), data('H1:J3'))


def auto():
    fresh()
    select('A1:C5')
    press('alt+d', 'f', 'f')
    time.sleep(.6)
    select('A1')
    press('alt+Down')
    time.sleep(1.2)
    write('w')
    press('Return')
    time.sleep(.8)
    check('AutoFilter: a value from the list', visible() == [1, 4, 5], visible())
    a, b = place('C1')
    w = sh.getCellRangeByName('C1').Size.Width * 96 / 2540
    mouse(int(a + w / 2 - 8), b)
    button(1)
    button(0)
    time.sleep(1.2)
    press('Home', 'Down', 'Down', 'Return')
    time.sleep(1.2)
    press('Tab')
    write('35')
    press('Return')
    time.sleep(.8)
    check('AutoFilter: the arrow, Custom', visible() == [1], visible())
    press('ctrl+z')
    time.sleep(.6)
    check('AutoFilter: Undo', visible() == [1, 4, 5], visible())
    for col, keys, want, what in (('A1', ('Home',), [1, 2, 3, 4, 5], '(All)'), ('C1', ('Home', 'Down'), [1, 4, 5], '(Top 10...)')):
        select(col)
        press('alt+Down')
        time.sleep(1.2)
        press(*keys, 'Return')
        time.sleep(1.2)
        if what != '(All)':
            press('Tab', 'ctrl+a')
            write('2')
            press('Return')
            time.sleep(.8)
        check('AutoFilter: ' + what, visible() == want, visible())
    press('alt+d', 'f', 'f')
    time.sleep(.6)
    check('AutoFilter off', visible() == [1, 2, 3, 4, 5], visible())


def subtotal():
    fresh()
    select('A2')
    press('alt+d', 'b')
    time.sleep(1.2)
    press('Return')
    time.sleep(.8)
    check('Subtotal', [x[2] for x in data('A1:C8')] == ['Sales', 10.0, 20.0, 30.0, 30.0, 40.0, 70.0, 100.0], data('A1:C8'))
    undone('Subtotal', 'A1:C5', LIST)


def seek():
    fresh()
    cell('E1').Formula = '=C2*2'
    select('E1')
    doc.UndoManager.clear()
    press('alt+t', 'g')
    time.sleep(1.2)
    press('Tab')
    write('50')
    press('Tab')
    drag('C2')
    press('Return')
    time.sleep(1.2)
    now = cell('C2').Value
    press('Escape')
    time.sleep(.5)
    check('Goal Seek: Cancel puts the old value back', abs(now - 25) < .01 and cell('C2').Value == 10 and not undo_title(), (now, cell('C2').Value, undo_title()))
    run('.uno:GoalSeekDialog')
    press('Tab')
    write('50')
    press('Tab')
    write('C2')
    press('Return')
    time.sleep(1.2)
    press('Return')
    time.sleep(.6)
    check('Goal Seek: OK', abs(cell('C2').Value - 25) < .01, cell('C2').Value)
    undone('Goal Seek', 'C2:C2', ((10.0,),))


def consolidate():
    fresh((('', 'Jan'), ('Ann', 1.0), ('Bob', 2.0), ('', ''), ('', 'Jan'), ('Bob', 5.0), ('Cid', 7.0)))
    select('H1')
    press('alt+d', 'n')
    time.sleep(1.2)
    drag('A1', 'B3')
    press('alt+a')
    time.sleep(.4)
    write('A5:B7')
    press('alt+a', 'alt+t', 'alt+l', 'Return')
    time.sleep(.8)
    check('Consolidate two ranges by their labels', data('H1:I4') == (('', 'Jan'), ('Ann', 1.0), ('Bob', 7.0), ('Cid', 7.0)), data('H1:I4'))
    undone('Consolidate', 'H1:I4', (('', ''),) * 4)


def columns():
    was = (('a,1,1/2/2000',), ('b,2,3/4/2001',), ('"c,d",3,x',))
    fresh(was)
    select('A1:A3')
    press('alt+d', 'u')
    time.sleep(1.2)
    press('Return')
    time.sleep(.3)
    press('alt+c', 'alt+f')
    time.sleep(.8)
    check('Text to Columns: commas', data('A1:C3') == (('a', 1.0, 36527.0), ('b', 2.0, 36954.0), ('c,d', 3.0, 'x')), data('A1:C3'))
    undone('Text to Columns', 'A1:C3', tuple((x[0], '', '') for x in was))


def protect():
    fresh()
    press('alt+t', 'p', 'p')
    time.sleep(1.2)
    press('alt+p')
    write('abc')
    press('Return')
    time.sleep(.6)
    write('abc')
    press('Return')
    time.sleep(.6)
    check('Protect Sheet with a password', sh.isProtected())
    press('alt+t', 'p', 'p')
    time.sleep(1.2)
    write('no')
    press('Return')
    time.sleep(1)
    press('Return')
    time.sleep(.4)
    check('Unprotect Sheet: a wrong password', sh.isProtected())
    run('.uno:Protect')
    write('abc')
    press('Return')
    time.sleep(.6)
    check('Unprotect Sheet', not sh.isProtected())
    sh.Charts.addNewByName('locked', Rectangle(9000, 6000, 9000, 6000), (sh.getCellRangeByName('A1:C5').RangeAddress,), True, True)
    for password in ('', 'abc'):                               # saved while protected: LibreOffice then left the chart locked for good
        select('B3')
        sh.protect(password)
        doc.storeToURL('file:///tmp/excel-boxes.xls', (PropertyValue('FilterName', 0, 'MS Excel 97', 0),))
        time.sleep(.5)
        run('.uno:Protect')
        if password:
            write(password)
            press('Return')
        time.sleep(.8)
        cell = chosen()
        ctrl.select(charts()[0])
        time.sleep(.3)
        check('a chart can be chosen again after saving and unprotecting' + ', with a password' * bool(password), not sh.isProtected() and 'Shape' in ctrl.Selection.ImplementationName, (cell, ctrl.Selection.ImplementationName))
    select('A1')
    sh.Charts.removeByName('locked')
    run('.uno:ToolProtectionDocument')
    press('Return')
    time.sleep(.6)
    on = doc.isProtected()
    run('.uno:ToolProtectionDocument')
    check('Protect Workbook, and at once off without a password', on and not doc.isProtected(), (on, doc.isProtected()))


def sheets():
    fresh()
    press('alt+e', 'm')
    time.sleep(1.2)
    press('alt+b', 'End', 'alt+c', 'Return')
    time.sleep(.8)
    check('Move or Copy: a copy at the end', doc.Sheets.ElementNames == ('Sheet1', 'Sheet2', 'Sheet1 (2)'), doc.Sheets.ElementNames)
    doc.UndoManager.undo()
    check('Move or Copy: Undo', doc.Sheets.ElementNames == ('Sheet1', 'Sheet2'), doc.Sheets.ElementNames)
    ctrl.setActiveSheet(sh)
    run('.uno:Move')
    press('alt+b', 'End', 'Return')
    time.sleep(.8)
    check('Move or Copy: move', doc.Sheets.ElementNames == ('Sheet2', 'Sheet1'), doc.Sheets.ElementNames)


BOXES = (('Paste Function', '.uno:FunctionDialog', 'H1'), ('Insert', '.uno:InsertCell', 'A2'), ('Delete', '.uno:DeleteCell', 'A2'), ('Go To', '.uno:FocusCellAddress', 'A2'), ('Find', '.uno:SearchDialog', 'A2'),
         ('Replace', 'slot:5961', 'A2'), ('Series', '.uno:FillSeries', 'C2:C5'), ('Define Name', '.uno:DefineName', 'C2:C5'), ('Create Names', '.uno:CreateNames', 'A1:C5'), ('Conditional Formatting', '.uno:ConditionalFormatDialog', 'C2'),
         ('Validation', '.uno:Validation', 'C2'), ('Advanced Filter', '.uno:DataFilterSpecialFilter', 'A2'), ('Goal Seek', '.uno:GoalSeekDialog', 'E1'),
         ('Consolidate', '.uno:DataConsolidate', 'H1'), ('Protect Sheet', '.uno:Protect', 'A1'), ('Protect Workbook', '.uno:ToolProtectionDocument', 'A1'), ('Move or Copy', '.uno:Move', 'A1'), ('Label Ranges', '.uno:DefineLabelRange', 'A2:A5'),
         ('Text to Columns', '.uno:TextToColumns', 'A2:A5'), ('Subtotal', '.uno:DataSubTotals', 'A2'), ('Chart Wizard', '.uno:InsertObjectChart', 'A2'))


def cancel():
    fresh()
    cell('E1').Formula = '=C2*2'
    doc.UndoManager.clear()
    doc.setModified(False)
    state = lambda: (data('A1:J8'), doc.UndoManager.getAllUndoActionTitles(), doc.isModified(), doc.Sheets.ElementNames, doc.NamedRanges.ElementNames, sh.isProtected(), len(sh.ConditionalFormats.getConditionalFormats()))
    for name, cmd, sel in BOXES:
        select(sel)
        was = state()
        there = opened(cmd)
        press('Tab', '1', 'Escape')
        time.sleep(.4)
        check('%s: its box opens, Esc changes nothing' % name, there != 'Microsoft Excel - Book1' and there not in ('', 'Microsoft Excel') and state() == was, (there, state(), was))


def zoom():
    fresh()
    ctrl.ZoomValue = 100
    x, y = ZOOM[0] + origin()[0], ZOOM[1] + origin()[1]
    into = lambda dx: (mouse(x + dx, y), button(1), button(0), time.sleep(.5))
    into(0)
    press('ctrl+a')
    write('130')
    press('Return')
    time.sleep(.8)
    check('Zoom box: a number that is typed', ctrl.ZoomValue == 130, ctrl.ZoomValue)
    press('Down')
    check('Zoom box: the keys go back to the sheet', chosen().endswith('A2') and not cell('A1').String == '130', chosen())
    into(24)
    time.sleep(.5)
    press('Home', 'Return')
    time.sleep(.8)
    check('Zoom box: the list', ctrl.ZoomValue == 200, ctrl.ZoomValue)
    ctrl.ZoomValue = 100


ZOOM = 604, 19                                                 # its field in the window of a new Excel, 1x, with the toolbars as they come


def keys():
    fresh()
    select('C2')
    press('Down', 'BackSpace')                                 # by the keys: a cell chosen through the API is a marked range
    time.sleep(.5)
    write('7')
    press('Return')
    time.sleep(.5)
    check('Backspace empties the cell and stays in it', cell('C3').Value == 7 and chosen().endswith('C4'), (cell('C3').String, chosen()))
    doc.Sheets.getByName('Sheet2').getCellRangeByName('A1').Value = 12
    select('E1')
    write('=Sheet2!A1*2')
    press('Return')
    time.sleep(.5)
    check('=Sheet2!A1*2 as it is typed in Excel', cell('E1').Value == 24, cell('E1').String)


FRUIT = (('', 'Apples', 'Pears', 'Plums'), ('Jan', 13.0, 8.0, 6.0), ('Feb', 8.0, 11.0, 3.0), ('Mar', 4.0, 7.0, 7.0), ('Apr', 8.0, 8.0, 9.0), ('May', 3.0, 5.0, 4.0))


def charts():
    return [sh.DrawPage.getByIndex(i) for i in range(sh.DrawPage.Count)]


def of(m):
    """(the type of the diagram, the cells of the series, the title)"""
    s = [x for cs in m.getFirstDiagram().getCoordinateSystems() for t in cs.getChartTypes() for x in t.getDataSeries()]
    return m.getDiagram().getDiagramType().rpartition('.')[2], [x.getDataSequences()[-1].getValues().getSourceRangeRepresentation().replace('$', '') for x in s], m.HasMainTitle and m.getTitle().String


def chart():
    fresh(FRUIT)
    for s in charts():
        sh.DrawPage.remove(s)
    doc.UndoManager.clear()
    select('B3')
    press('alt+i', 'h')
    time.sleep(2)
    press('alt+c', 'Down', 'Down')                             # Line
    time.sleep(1)
    press('Return')
    time.sleep(1.5)
    press('ctrl+a')
    write('=Sheet1!$A$1:$C$6')
    time.sleep(1.2)
    press('Return')
    time.sleep(1.2)
    write('Fruit')
    press('Return')
    time.sleep(1.2)
    press('Return')
    time.sleep(2)
    got = of(charts()[0].Model) if charts() else None
    check('Chart Wizard: a line chart of two series with a title', got == ('LineDiagram', ['Sheet1!B2:B6', 'Sheet1!C2:C6'], 'Fruit'), got)
    check('Chart Wizard: one Undo step', len(doc.UndoManager.getAllUndoActionTitles()) == 1, doc.UndoManager.getAllUndoActionTitles())
    doc.UndoManager.undo()
    check('Chart Wizard: Undo', not charts(), len(charts()))
    select('A1:D6')
    run('.uno:InsertObjectChart')
    time.sleep(1)
    press('Return')
    time.sleep(1.2)
    press('ctrl+Tab')
    time.sleep(.5)
    press('Tab', 'alt+r')                                       # the first series goes
    time.sleep(1)
    press('alt+f')
    time.sleep(2)
    got = of(charts()[0].Model) if charts() else None
    check('Chart Wizard: Series > Remove, Finish', got == ('BarDiagram', ['Sheet1!C2:C6', 'Sheet1!D2:D6'], False), got)
    select('A1:D6')
    run('.uno:InsertObjectChart')
    time.sleep(1)
    press('Return')
    time.sleep(1.2)
    press('Return')
    time.sleep(1.2)
    press('Return')
    time.sleep(1.2)
    press('alt+s', 'Return')
    time.sleep(2)
    n = doc.Sheets.ElementNames
    check('Chart Wizard: as new sheet', 'Chart1' in n and doc.Sheets.getByName('Chart1').DrawPage.Count == 1, n)
    doc.UndoManager.undo()
    check('Chart Wizard: as new sheet: Undo', doc.Sheets.ElementNames == ('Sheet1', 'Sheet2'), doc.Sheets.ElementNames)
    # the chart that is there: its type and its cells
    ctrl.setActiveSheet(sh)
    ctrl.select(charts()[0])
    run('.uno:ObjectMenue?VerbID:short=0')
    time.sleep(1)
    f = new('com.sun.star.frame.Desktop').getCurrentFrame()
    m = f.Controller.Model
    go = lambda c: (new('com.sun.star.frame.DispatchHelper').executeDispatch(f, 'paneless.office:Chart?' + c, '', 0, ()), time.sleep(2))
    go('Type')
    press('alt+c', 'Down', 'Return')
    time.sleep(1.5)
    check('Chart Type: Bar', of(m)[0] == 'BarDiagram' and m.getDiagram().Vertical, of(m))
    go('Source')
    press('ctrl+a')
    write('=Sheet1!$A$1:$B$4')
    time.sleep(1)
    press('Return')
    time.sleep(1.5)
    check('Source Data: other cells', of(m)[1] == ['Sheet1!B2:B4'], of(m))
    m.UndoManager.undo()
    m.UndoManager.undo()
    check('Chart Type and Source Data: Undo', of(m)[1] == ['Sheet1!C2:C6', 'Sheet1!D2:D6'] and not m.getDiagram().Vertical, of(m))
    select('A1')
    for s in charts():
        sh.DrawPage.remove(s)


def form():
    """the format boxes of an opened chart: one change by the keys in each, Undo, a double click, and what an .xls file keeps"""
    fresh(FRUIT)
    for s in charts():
        sh.DrawPage.remove(s)
    select('A1:D6')
    run('.uno:InsertObjectChart')
    time.sleep(1)
    press('alt+f')
    time.sleep(2)
    shape = charts()[0]
    check('a new chart moves and sizes with cells', shape.Anchor.supportsService('com.sun.star.sheet.SheetCell') and shape.ResizeWithCell)
    low = frame.ComponentWindow.getPosSize().Y
    x0, y0 = place('A1')
    ctrl.select(shape)
    run('.uno:ObjectMenue?VerbID:short=0')
    time.sleep(1)
    y0 += frame.ComponentWindow.getPosSize().Y - low           # other toolbars with a chart
    f = new('com.sun.star.frame.Desktop').getCurrentFrame()
    c, m = f.Controller, f.Controller.Model
    d, um = m.getDiagram(), m.UndoManager
    ser = lambda n=1: m.getFirstDiagram().getCoordinateSystems()[0].getChartTypes()[0].getDataSeries()[n]
    axis, one = 'CID/D=0:CS=0:Axis=1,0', 'CID/D=0:CS=0:CT=0:Series=1'

    def do(what, part, keys, get, want):
        c.select(part)
        was = get()
        new('com.sun.star.frame.DispatchHelper').executeDispatch(f, 'paneless.office:Chart?Format', '', 0, ())
        time.sleep(1.6)
        press(*keys)
        press('Return')
        time.sleep(1.1)
        got = get()
        n = um.isUndoPossible()
        if n:
            um.undo()
        back = get()
        if n:
            um.redo()
        check('Format %s' % what, got == want and back == was and get() == want, (got, 'Undo', back))
    do('Axis: Maximum', axis, ('ctrl+Tab', 'alt+x', 'Tab', '2', '0'), lambda: (d.YAxis.Max, d.YAxis.AutoMax), (20.0, False))
    do('Axis: Bold, 14', axis, ('ctrl+Tab', 'ctrl+Tab', 'alt+o', 'b', 'Tab', '1', '4'), lambda: (d.YAxis.CharWeight, d.YAxis.CharHeight), (150.0, 14.0))
    do('Axis: Currency', axis, ('ctrl+Tab', 'ctrl+Tab', 'ctrl+Tab', 'alt+c', 'c'), lambda: m.getNumberFormats().getByKey(d.YAxis.NumberFormat).FormatString, '$#,##0.00')
    do('Axis: 45 degrees', 'CID/D=0:CS=0:Axis=0,0', ('ctrl+shift+Tab', 'alt+d', '4', '5'), lambda: d.XAxis.TextRotation, 4500)
    do('Data Series: no border', one, ('alt+n',), lambda: ser().BorderStyle.value, 'NONE')
    do('Data Series: Show value', one, ('ctrl+Tab', 'ctrl+Tab', 'ctrl+Tab', 'alt+v'), lambda: ser().Label.ShowNumber, True)
    do('Data Series: Error Bars, 5 %', one, ('ctrl+Tab', 'ctrl+Tab', 'alt+e'), lambda: ser().ErrorBarY and (ser().ErrorBarY.ErrorBarStyle, ser().ErrorBarY.PositiveError), (4, 5.0))
    do('Data Series: Gap width', one, ('ctrl+shift+Tab', 'alt+w', '5', '0'), lambda: d.YAxis.GapWidth, 50)
    do('Data Series: Move Up', one, ('ctrl+shift+Tab', 'ctrl+shift+Tab', 'alt+u'), lambda: [ser(i).Color for i in range(3)], [0x993366, 0x9999FF, 0xFFFFCC])
    do('Legend: Bottom', 'CID/D=0:Legend=', ('ctrl+shift+Tab', 'alt+b'), lambda: m.Legend.Alignment.value, 'BOTTOM')
    do('Plot Area: None', 'CID/D=0', ('alt+e',), lambda: d.Wall.FillStyle.value, 'NONE')
    # a double click opens our box, not LibreOffice's
    p, z = shape.Position, shape.Size
    c.select('CID/Page=')
    time.sleep(.5)
    top = sh.getCellRangeByName('A1')
    px = lambda v: round(v * 96 / 2540)
    mouse(x0 - px(top.Size.Width) // 2 + px(p.X + z.Width * .92), y0 - px(top.Size.Height) // 2 + px(p.Y + z.Height) - 9)
    for wait in (.9, .02, 1.6):
        button(1)
        button(0)
        time.sleep(wait)
    at = active()
    check('a double click opens Format Chart Area', at == 'Format Chart Area', at)
    press('Escape')
    time.sleep(.5)
    for part, cmd, title in ((axis, 'FormatAxis', 'Format Axis'), (one, 'FormatSelection', 'Format Data Series'), (one, 'DiagramType', 'Chart Type'), (one, 'DataRanges', 'Source Data')):
        c.select(part)
        new('com.sun.star.frame.DispatchHelper').executeDispatch(f, '.uno:' + cmd, '', 0, ())
        time.sleep(1.6)
        at = active()
        check('.uno:%s opens %s' % (cmd, title), at == title, at)
        press('Escape')
        time.sleep(.5)
    n = len(um.getAllUndoActionTitles())
    c.select(axis)
    press('ctrl+1')
    time.sleep(1.6)
    at = active()
    press('ctrl+Tab', 'alt+r', 'Escape')
    time.sleep(.5)
    check('Ctrl+1; Esc changes nothing', at == 'Format Axis' and not d.YAxis.ReverseDirection and len(um.getAllUndoActionTitles()) == n, at)
    select('A1')

    def look(b):
        s = b.Sheets.getByIndex(0).DrawPage.getByIndex(0)
        m = s.Model
        d = m.getDiagram()
        q = [x for t in m.getFirstDiagram().getCoordinateSystems()[0].getChartTypes() for x in t.getDataSeries()]
        return {'maximum': d.YAxis.Max == 20, 'font': (d.YAxis.CharWeight, d.YAxis.CharHeight) == (150.0, 14.0), 'number': '$' in m.getNumberFormats().getByKey(d.YAxis.NumberFormat).FormatString,
                'turn': d.XAxis.TextRotation == 4500, 'border': q[0].BorderStyle.value == 'NONE', 'labels': bool(q[0].Label.ShowNumber), 'errors': bool(q[0].ErrorBarY), 'gap': d.YAxis.GapWidth == 50,
                'order': [x.Color for x in q] == [0x993366, 0x9999FF, 0xFFFFCC], 'legend': m.Legend.Alignment.value == 'BOTTOM', 'plot area': d.Wall.FillStyle.value == 'NONE'}
    got = reopened(look)
    # what is lost there: "Move and size with cells" (LibreOffice's .xls import ties every chart to the sheet)
    check('.xls keeps the formats of the chart', all(got.values()), 'lost: ' + ', '.join(k for k, v in got.items() if not v))
    for s in charts():
        sh.DrawPage.remove(s)


def chartmenu():
    """the Chart menu: Add Data, Add Trendline, 3-D View, and the X Error Bars page of a scatter chart; Undo, Esc, refusals and the .xls file"""
    fresh(FRUIT)
    for s in charts():
        sh.DrawPage.remove(s)
    sh.getCellRangeByName('F1:F6').setDataArray((('Kiwis',), (5.0,), (6.0,), (7.0,), (8.0,), (9.0,)))
    select('A1:D6')
    run('.uno:InsertObjectChart')
    time.sleep(1)
    press('alt+f')
    time.sleep(2)
    ctrl.select(charts()[0])
    run('.uno:ObjectMenue?VerbID:short=0')
    time.sleep(1)
    f = new('com.sun.star.frame.Desktop').getCurrentFrame()
    c, m = f.Controller, f.Controller.Model
    um = m.UndoManager
    ser = lambda: [s for t in m.getFirstDiagram().getCoordinateSystems()[0].getChartTypes() for s in t.getDataSeries()]
    one = 'CID/D=0:CS=0:CT=0:Series=1'

    def do(what, letter, keys, get, want, part=one):
        c.select(part)
        was, n = get(), len(um.getAllUndoActionTitles())
        press('alt+c', letter)
        time.sleep(1.6)
        write(keys) if isinstance(keys, str) else press(*keys)
        press('Return')
        time.sleep(1.2)
        got, k = get(), len(um.getAllUndoActionTitles()) - n
        if k:
            um.undo()
        back = get()
        if k:
            um.redo()
        check(what, got == want and back == was and get() == want and k == 1, (got, 'Undo', back, k))

    # Add Data
    c.select(one)
    press('alt+c', 'a')
    time.sleep(1.6)
    at = active()
    write('=nothing!')
    press('Return')
    time.sleep(.8)
    told = active()
    press('Return')
    time.sleep(.3)
    still = active()
    press('Escape')
    time.sleep(.5)
    check('Add Data: a wrong range is refused, Esc changes nothing', (at, told, still) == ('Add Data', 'Microsoft Excel', 'Add Data') and len(ser()) == 3 and not um.isUndoPossible(), (at, told, still, len(ser())))
    names = lambda: [' '.join(s.getDataSequences()[0].getLabel().getData()) for s in ser()]
    do('Add Data: F1:F6', 'a', '=f1:f6', names, ['Apples', 'Pears', 'Plums', 'Kiwis'])
    values = ser()[3].getDataSequences()[0].getValues()
    check('Add Data: the cells themselves', values.getSourceRangeRepresentation().replace('$', '').endswith('F2:F6'), values.getSourceRangeRepresentation())

    # Add Trendline
    def trends(i=1):
        return [(x.getServiceName().rpartition('.')[2][:-15], x.CurveName) for x in ser()[i].getRegressionCurves()]
    do('Add Trendline: Linear', 'r', (), trends, [('Linear', 'Linear (Pears)')])
    ser()[1].removeRegressionCurve(ser()[1].getRegressionCurves()[0])
    do('Add Trendline: Polynomial, order 3', 'r', ('alt+p', 'alt+r', 'ctrl+a', '3'), lambda: [(x.PolynomialDegree, x.CurveName) for x in ser()[1].getRegressionCurves() if hasattr(x, 'PolynomialDegree')], [(3, 'Poly. (Pears)')])
    ser()[1].removeRegressionCurve(ser()[1].getRegressionCurves()[0])
    do('Add Trendline: Moving Average of Apples', 'r', ('alt+m', 'alt+s', 'Up'), lambda: trends(0), [('MovingAverage', '2 per. Mov. Avg. (Apples)')])
    eq = lambda: [(x.CurveName, x.ExtrapolateForward, x.ForceIntercept, x.InterceptValue, x.getEquationProperties().ShowEquation, x.getEquationProperties().ShowCorrelationCoefficient) for x in ser()[1].getRegressionCurves()]
    do('Add Trendline: the Options page', 'r', ('ctrl+Tab', 'alt+c', 'Tab', *'trend', 'alt+f', 'ctrl+a', '2', 'alt+i', 'Tab', 'ctrl+a', '4', 'alt+e', 'alt+r'), eq, [('trend', 2.0, True, 4.0, True, True)])

    # 3-D View: first a flat chart, for which Excel greys it; then a chart with depth
    d = m.getDiagram()
    ser()[1].removeRegressionCurve(ser()[1].getRegressionCurves()[0])
    ser()[0].removeRegressionCurve(ser()[0].getRegressionCurves()[0])
    d.Dim3D = True
    time.sleep(.5)
    d = m.getDiagram()
    see = lambda: (d.RotationHorizontal, d.RotationVertical, d.Perspective, d.RightAngledAxes)
    was = see()
    do('3-D View', 'v', ('ctrl+a', *'25', 'alt+r', 'ctrl+a', *'330', 'alt+p', 'ctrl+a', *'40'), see, (25, -30, 40, False))
    press('alt+c', 'v')
    time.sleep(1.6)
    press('ctrl+a', *'50', 'alt+a')
    time.sleep(1)
    on = see()
    press('Escape')
    time.sleep(.5)
    check('3-D View: Apply does it at once', on[0] == 50 and see()[0] == 50 and was[0] != 50, (was, on, see()))
    press('alt+c', 'v')
    time.sleep(1.6)
    press('ctrl+a', *'95', 'Return')
    time.sleep(.7)
    told = active()
    press('Return', 'Escape')
    time.sleep(.5)
    check('3-D View: 95 degrees are refused', told == 'Microsoft Excel' and see()[0] == 50, told)
    select('A1')

    def turned(b):
        s = b.Sheets.getByIndex(0).DrawPage.getByIndex(0)
        d = s.Model.getDiagram()
        return {'depth': d.Dim3D, 'elevation': d.RotationHorizontal == 50, 'rotation': d.RotationVertical % 360 == 330, 'perspective': d.Perspective == 40,
                'the added series': len([x for t in s.Model.getFirstDiagram().getCoordinateSystems()[0].getChartTypes() for x in t.getDataSeries()]) == 4}
    got = reopened(turned)
    check('.xls keeps the added data and the view', all(got.values()), 'lost: ' + ', '.join(k for k, v in got.items() if not v))

    # a scatter chart: both error bars, and a trendline in the file
    ctrl.select(charts()[0])
    run('.uno:ObjectMenue?VerbID:short=0')
    time.sleep(1)
    f = new('com.sun.star.frame.Desktop').getCurrentFrame()
    c, m = f.Controller, f.Controller.Model
    um = m.UndoManager
    m.getDiagram().Dim3D = False
    m.setDiagram(m.createInstance('com.sun.star.chart.XYDiagram'))
    time.sleep(.5)
    bars = lambda: [x and (x.ErrorBarStyle, x.PositiveError) for x in (ser()[1].ErrorBarX, ser()[1].ErrorBarY)]
    c.select(one)
    was = bars()
    new('com.sun.star.frame.DispatchHelper').executeDispatch(f, '.uno:InsertMenuXErrorBars', '', 0, ())
    time.sleep(1.8)
    at = active()
    press('alt+e', 'Return')
    time.sleep(1.2)
    check('X Error Bars of a scatter chart: 5 %', at == 'Format Data Series' and bars() == [(4, 5.0), was[1]], (at, was, bars()))
    do('Add Trendline to it', 'r', (), trends, [('Linear', 'Linear (Pears)')])
    select('A1')

    def look(b):
        m = b.Sheets.getByIndex(0).DrawPage.getByIndex(0).Model
        s = [x for t in m.getFirstDiagram().getCoordinateSystems()[0].getChartTypes() for x in t.getDataSeries()][1]
        return {'X error bars': bool(s.ErrorBarX), 'the trendline': [x.getServiceName().rpartition('.')[2] for x in s.getRegressionCurves()] == ['LinearRegressionCurve']}
    got = reopened(look)
    check('.xls keeps error bars and trendline', all(got.values()), 'lost: ' + ', '.join(k for k, v in got.items() if not v))
    for s in charts():
        sh.DrawPage.remove(s)


def more():
    """what the steps above leave out"""
    fresh()
    sh.getCellRangeByName('G1:G5').setDataArray(((1.0,), (2.0,), (3.0,), (4.0,), (5.0,)))
    cell('C3').String = ''
    select('C2:C4')
    run('.uno:Copy')
    select('G1')
    run('.uno:PasteSpecial')
    press('alt+v', 'alt+b', 'Return')
    time.sleep(1)
    check('Paste Special: Skip blanks', data('G1:G3') == ((10.0,), (2.0,), (30.0,)), data('G1:G3'))
    select('H1')
    run('.uno:PasteSpecial')
    press('alt+t', 'Return')
    time.sleep(1)
    check('Paste Special: Formats brings no values', data('H1:H3') == (('',),) * 3, data('H1:H3'))

    fresh((('East', 'west'), ('West', 'x'), ('Westend', 'West')))
    cell('E1').Formula = '="We"&"st"'
    # the box remembers its ticks after a search
    for keys, want, what in ((('alt+c',), ['A2', 'A3', 'B3', 'A2'], 'Match case'), (('alt+o',), ['A2', 'B3', 'A2', 'B3'], 'and entire cells only'), (('alt+o', 'alt+c', 'alt+l', 'v'), None, 'in values')):
        select('A1')
        press('ctrl+f')
        time.sleep(1.2)
        press('ctrl+a')
        write('West')
        press(*keys)
        a = []
        for _ in range(4):
            press('alt+f')
            time.sleep(.5)
            a.append(chosen().split('.')[1])
        if want is None:
            press('alt+l', 'f', 'alt+f')
        press('Escape')
        time.sleep(.4)
        check('Find: ' + what, 'E1' in a if want is None else a == want, a)

    fresh(((36526.0, 'Mon'), ('', ''), ('', '')))
    select('A1:A3')
    run('.uno:FillSeries')
    press('alt+d', 'alt+m', 'Return')
    time.sleep(.6)
    check('Series: Date, Month', data('A1:A3') == ((36526.0,), (36557.0,), (36586.0,)), data('A1:A3'))
    select('B1:B3')
    run('.uno:FillSeries')
    press('alt+f', 'Return')
    time.sleep(.6)
    check('Series: AutoFill', data('B1:B3') == (('Mon',), ('Tue',), ('Wed',)), data('B1:B3'))

    fresh((('Name',), ('Ann',), ('Bob',), ('Ann',), ('Bob',)))
    select('A2')
    run('.uno:DataFilterSpecialFilter')
    press('alt+r', 'Return')
    time.sleep(.8)
    check('Advanced Filter: Unique records only', visible() == [1, 2, 3], visible())

    fresh()
    select('C2')
    run('.uno:DataSubTotals')
    press('alt+p', 'Return')
    time.sleep(.8)
    breaks = [i + 1 for i in range(1, 9) if sh.Rows.getByIndex(i).IsManualPageBreak]
    check('Subtotal: Page break between groups', len(breaks) >= 1, breaks)
    select('C2')
    run('.uno:DataSubTotals')
    press('alt+r')
    time.sleep(.8)
    check('Subtotal: Remove All', data('A1:C5') == LIST and data('A6:C8') == (('', '', ''),) * 3, data('A1:C8'))

    fresh((('', 'Jan'), ('Ann', 1.0), ('Bob', 2.0)))
    select('H1')
    run('.uno:DataConsolidate')
    write('A1:B3')
    press('alt+a', 'alt+t', 'alt+l', 'alt+s', 'Return')
    time.sleep(1)
    press('Return')
    time.sleep(.4)
    check('Consolidate: links beside the source are refused, the box stays open', active() == 'Consolidate' and not undo_title(), (active(), undo_title()))
    press('Escape')
    time.sleep(.4)
    s2 = doc.Sheets.getByIndex(1)
    ctrl.setActiveSheet(s2)
    ctrl.select(s2.getCellRangeByName('A1'))
    run('.uno:DataConsolidate')
    write('Sheet1!A1:B3')
    press('alt+a', 'alt+t', 'alt+l', 'alt+s', 'Return')
    time.sleep(1)
    links = [c for r in s2.getCellRangeByName('A1:C9').getFormulaArray() for c in r if c.startswith('=')]
    check('Consolidate: Create links to source data', any('Sheet1' in c and 'B$2' in c for c in links), links)
    s2.clearOutline()

    fresh((('ab  cd',), ('ef  gh',)))
    select('A1:A2')
    run('.uno:TextToColumns')
    press('alt+w', 'Return')
    time.sleep(.5)
    press('Return')
    time.sleep(.5)
    press('alt+e', 'ctrl+a')
    write('D1')
    press('alt+f')
    time.sleep(.8)
    check('Text to Columns: Fixed width, to another place', data('D1:E2') == (('ab', 'cd'), ('ef', 'gh')) and data('A1:B1') == (('ab  cd', ''),), (data('D1:E2'), data('A1:B1')))

    fresh()
    select('C2:C5')
    run('.uno:ConditionalFormatDialog')
    press('Down')
    time.sleep(.6)
    press('Tab')
    write('=C2>25')
    press('alt+f')
    time.sleep(1.2)
    press('alt+o')
    write('b')
    press('Return')
    time.sleep(.6)
    press('Return')
    time.sleep(.8)
    f = sh.ConditionalFormats.getConditionalFormats()
    e = f[0].getByIndex(0) if f else None
    check('Conditional Formatting: Formula Is', e is not None and e.Operator == 24 and e.Formula1 == 'C2>25' and doc.StyleFamilies.getByName('CellStyles').getByName(e.StyleName).CharWeight == 150, e and (e.Operator, e.Formula1))

    fresh()
    select('A1:C5')
    run('.uno:DataFilterAutoFilter')
    select('C1')
    press('alt+Down')
    time.sleep(1.2)
    press('Home', 'Down', 'Return')
    time.sleep(1.2)
    press('Down', 'Tab', 'ctrl+a')
    write('25')
    press('Tab', 'Down', 'Return')
    time.sleep(.8)
    check('AutoFilter: Bottom 25 Percent', visible() == [1, 2], visible())
    select('A1:C5')
    run('.uno:DataFilterAutoFilter')

    fresh()
    n = frames.Count
    run('.uno:Move')
    press('alt+t', 'Home', 'alt+c', 'Return')
    time.sleep(3)
    other = [f for f in (frames.getByIndex(i) for i in range(frames.Count)) if f != frame and f.getController() and hasattr(f.getController().getModel(), 'Sheets')]
    got = [f.getController().getModel().Sheets.getByIndex(0).getCellRangeByName('A1:C5').getDataArray() for f in other]
    check('Move or Copy: a copy in a new book', frames.Count == n + 1 and got == [LIST] and doc.Sheets.Count == 2, (n, frames.Count, got))
    for f in other:
        m = f.getController().getModel()
        m.setModified(False)
        m.close(True)
    time.sleep(1)
    frame.ContainerWindow.setFocus()


def saved():
    """an .xls file keeps the name, the protection, the filter, and the chart of the wizard"""
    fresh()
    select('C2:C5')
    opened('.uno:DefineName')
    press('ctrl+a')
    write('Money')
    press('Return')
    time.sleep(.8)
    select('A1:C5')
    run('.uno:DataFilterAutoFilter')
    select('B1:C5')
    opened('.uno:InsertObjectChart')
    time.sleep(1)
    press('alt+f')
    time.sleep(2)
    sh.protect('')

    def look(d):
        s, u = d.Sheets.getByIndex(0), d.getPropertyValue('UnnamedDatabaseRanges')
        return 'Money' in d.NamedRanges.ElementNames, s.isProtected(), bool(u.hasByTable(0) and u.getByTable(0).AutoFilter), of(s.DrawPage.getByIndex(s.DrawPage.Count - 1).Model)[:2]
    got = reopened(look)
    check('.xls: name, protection, AutoFilter and chart are kept', got == (True, True, True, ('BarDiagram', ['Sheet1!C2:C5'])), got)
    run('.uno:Protect')
    for s in charts():
        if s.supportsService('com.sun.star.drawing.OLE2Shape'):
            sh.DrawPage.remove(s)
    select('A1:C5')
    run('.uno:DataFilterAutoFilter')


STEPS = {f.__name__: f for f in (function, paste, insert_delete, goto, find, series, names, conditions, validation, filters, auto, subtotal, seek, consolidate, columns, protect, sheets, zoom, keys, chart, form, chartmenu, more, saved, cancel)}
for s in sys.argv[1:] or STEPS:
    try:
        STEPS[s]()
    except Exception as e:
        press('Escape', 'Escape')
        check(s, False, '%s %s' % (type(e).__name__, e))
sys.exit(bool(bad))
