#!/usr/bin/python3
"""Excel's Format Cells, Page Setup, Style, AutoFormat, Row Height, Column Width and Standard Width, worked by the keyboard (XTEST), every result asked
from the workbook, also after saving as .xls and opening again.  In a throw-away machine, as the user, with a new Excel and nothing else on the screen:
  paneless-office excel --calc --norestore --accept='pipe,name=probe;urp'
  excelcells.py [STEP ...]     one line for each check; exit code 1 if one failed; all of it takes about three minutes, a step 5 to 20 seconds
Steps: cancel number custom align font border patterns protect many page header sheet sizes standard styles auto locked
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
ALL = ['cancel', 'number', 'custom', 'align', 'font', 'border', 'patterns', 'protect', 'many', 'page', 'header', 'sheet', 'sizes', 'standard', 'styles', 'auto', 'locked']
steps = sys.argv[1:] or ALL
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
        time.sleep(0.12)


SIGNS = {' ': 'space', '-': 'minus', '.': 'period', '$': 'dollar', '#': 'numbersign', ',': 'comma', ':': 'colon', '0': '0', '&': 'ampersand', '[': 'bracketleft', ']': 'bracketright', '"': 'quotedbl'}


def write(text):
    for c in text:
        big = c.isupper() or c in '$#:&"'
        if big:
            key('Shift_L', 1)
        key(SIGNS.get(c, c))
        if big:
            key('Shift_L', 0)
    time.sleep(0.3)


def check(what, good, more=''):
    global bad
    bad += not good
    print('%-4s %s%s' % ('ok' if good else 'FAIL', what, '' if good else '   ' + repr(more)), flush=True)


def focus():
    w, how = ctypes.c_ulong(), ctypes.c_int()
    X.XGetInputFocus(ctypes.c_void_p(D), ctypes.byref(w), ctypes.byref(how))
    return w.value


def moved(old, limit=4.0):
    """until another window has the keys"""
    end = time.time() + limit
    while time.time() < end and focus() in (0, 1, old):
        time.sleep(0.05)
    time.sleep(0.35)


def run(cmd):
    old = focus()
    new('com.sun.star.frame.DispatchHelper').executeDispatch(frame, cmd, '', 0, ())
    moved(old)


sheet = doc.Sheets.getByIndex(0)
um = doc.UndoManager
front = {'cells': 0, 'page': 0}                 # both boxes remember the page that was in front


def R(name):
    return sheet.getCellRangeByName(name)


def new_table():
    while um.isUndoPossible():
        um.undo()
    sheet.getCellRangeByName('A1:Z200').clearContents(1023)
    R('A1:E5').setFormulaArray((('', 'Jan', 'Feb', 'Mar', 'Total'), ('East', 7, 7, 5, '=SUM(B2:D2)'), ('West', 6, 4, 7, '=SUM(B3:D3)'), ('South', 8, 7, 9, '=SUM(B4:D4)'),
                                ('Total', '=SUM(B2:B4)', '=SUM(C2:C4)', '=SUM(D2:D4)', '=SUM(E2:E4)')))
    sheet.Columns.OptimalWidth = sheet.Rows.OptimalHeight = True
    sheet.Columns.Width = 1693
    um.clear()


def choose(name):
    frame.Controller.select(R(name))
    frame.ContainerWindow.setFocus()
    time.sleep(0.3)


def cells(name, tab):
    choose(name)
    run('.uno:FormatCellDialog')
    turn('cells', tab, 6)


def turn(box, tab, n):
    for _ in range((tab - front[box]) % n):
        press('ctrl+Tab')
    front[box] = tab


def ok(wait=0.0):
    old = focus()
    press('Return')
    moved(old)
    time.sleep(wait)


def again():
    """the workbook as .xls, opened again; the first sheet"""
    ps = []
    for k, v in (('FilterName', 'MS Excel 97'), ('Overwrite', True)):
        p = PropertyValue()
        p.Name, p.Value = k, v
        ps.append(p)
    doc.storeToURL('file:///tmp/excelcells.xls', tuple(ps))
    p = PropertyValue()
    p.Name, p.Value = 'Hidden', True
    d = new('com.sun.star.frame.Desktop').loadComponentFromURL('file:///tmp/excelcells.xls', '_blank', 0, (p,))
    return d


def code(c, d=None):
    return (d or doc).NumberFormats.getByKey(c.NumberFormat).FormatString


def once(what):
    check(what + ': one step of Undo', um.getAllUndoActionTitles() == (what,), um.getAllUndoActionTitles())


def cancel():
    new_table()
    for name, cmd, keys in (('Format Cells', '.uno:FormatCellDialog', ('alt+c', 'Down', 'Down')), ('Page Setup', '.uno:PageFormatDialog', ('alt+l',)), ('Style', '.uno:DesignerDialog', ('alt+n',)),
                            ('AutoFormat', '.uno:AutoFormat', ('Down',)), ('Row Height', '.uno:RowHeight', ('4', '0')), ('Column Width', '.uno:ColumnWidth', ('4', '0'))):
        choose('B2')
        old = sheet.Rows.getByIndex(1).Height, sheet.Columns.getByIndex(1).Width, R('B2').NumberFormat, sheet.PageStyle
        run(cmd)
        press(*keys, 'Escape')
        time.sleep(0.8)
        now = sheet.Rows.getByIndex(1).Height, sheet.Columns.getByIndex(1).Width, R('B2').NumberFormat, sheet.PageStyle
        check(name + ': Esc changes nothing', now == old and not um.getAllUndoActionTitles(), (old, now, um.getAllUndoActionTitles()))


def number():
    new_table()
    R('B2').Value = -1234.5678
    um.clear()
    cells('B2', 0)
    press('alt+c', 'Down', 'alt+u', 'alt+n', 'Down', 'Down', 'Down')
    ok()
    check('Number, 1000 separator, red in brackets', code(R('B2')) == '#,##0.00_);[RED](#,##0.00)', code(R('B2')))
    once('Format Cells')
    um.undo()
    check('Format Cells: Undo', code(R('B2')) == 'General', code(R('B2')))
    um.redo()
    cells('B2', 0)
    press('Escape')
    for n, keys, want in ((2, ('alt+d', 'Up'), '$#,##0.000_);[RED]($#,##0.000)'), (3, (), '_($* #,##0.00_);_($* (#,##0.00);_($* "-"??_);_(@_)'), (4, ('alt+t', 'Home', 'Down'), 'M/D/YY'),
                          (5, ('alt+t', 'Home'), 'H:MM'), (6, (), '0.00%'), (7, ('alt+t', 'Down', 'Down'), '# ???/???'), (8, (), '0.00E+00'), (9, (), '@'), (10, ('alt+t', 'Down', 'Down', 'Down'), '000-00-0000')):
        R('B2').NumberFormat = 0
        cells('B2', 0)
        press('alt+c', *['Down'] * n, *keys)
        ok()
        check('Category %d: %s' % (n, want), code(R('B2')) == want.replace('_);[RED]($#,##0.000)', '') if n == 2 else code(R('B2')) == want, code(R('B2')))
    d = again()
    check('.xls keeps the format', code(d.Sheets.getByIndex(0).getCellRangeByName('B2'), d) == '000-00-0000', code(d.Sheets.getByIndex(0).getCellRangeByName('B2'), d))
    d.close(True)


def custom():
    new_table()
    cells('B2', 0)
    press('alt+c', 'End', 'alt+t', 'ctrl+a')
    write('0.0000" kg"')
    time.sleep(0.6)
    ok()
    check('Custom: a code of one\'s own', code(R('B2')) == '0.0000" kg"' and R('B2').String == '7.0000 kg', (code(R('B2')), R('B2').String))
    cells('B2', 0)
    press('alt+t', 'ctrl+a')
    write('0.0[')
    time.sleep(0.6)
    press('Return'); time.sleep(0.6); press('Return', 'Escape'); time.sleep(0.6)
    check('Custom: a wrong code is refused', code(R('B2')) == '0.0000" kg"', code(R('B2')))
    cells('B2', 0)
    press('alt+d'); time.sleep(0.5)                                 # a button pressed by its letter stays down for a quarter of a second
    ok()
    check('Custom: Delete gives the cells General', code(R('B2')) == 'General', code(R('B2')))


def align():
    new_table()
    cells('B2:C3', 1)
    press('alt+h', 'Down', 'alt+i', 'ctrl+a')
    write('2')
    press('alt+v', 'Up', 'alt+w', 'alt+d', 'ctrl+a')
    write('45')
    ok()
    r = R('C3')
    got = r.HoriJustify.value, r.ParaIndent, r.VertJustify, r.IsTextWrapped, r.RotateAngle
    check('Left, indent 2, center, wrap, 45 degrees', got == ('LEFT', 706, 2, True, 4500), got)
    once('Format Cells')
    d = again()
    r = d.Sheets.getByIndex(0).getCellRangeByName('C3')
    got = r.HoriJustify.value, round(r.ParaIndent / 353), r.VertJustify, r.IsTextWrapped, r.RotateAngle
    check('.xls keeps it', got == ('LEFT', 2, 2, True, 4500), got)
    d.close(True)
    new_table()
    cells('B2:C3', 1)
    press('alt+m', 'Return'); time.sleep(0.7)
    ok()
    check('Merge cells keeps the upper left value only', R('B2:C3').IsMerged and [c for r in R('B2:C3').DataArray for c in r] == [7, '', '', ''], R('B2:C3').DataArray)
    once('Format Cells')
    um.undo()
    check('Merge: Undo', not R('B2:C3').IsMerged and R('C3').Value == 4, R('B2:C3').DataArray)


def font():
    new_table()
    cells('A2:A4', 2)
    press('alt+f', 'ctrl+a')
    write('Times New Roman')
    press('alt+o', 'ctrl+a')
    write('Bold Italic')
    press('alt+s', 'ctrl+a')
    write('14')
    press('alt+u', 'Down', 'Down', 'alt+k', 'alt+e')
    ok()
    r = R('A3')
    got = r.CharFontName, r.CharWeight, r.CharPosture.value, r.CharHeight, r.CharUnderline, r.CharStrikeout, r.createTextCursor().CharEscapement
    check('Times New Roman, bold italic, 14, double, struck, superscript', got == ('Times New Roman', 150, 'ITALIC', 14, 2, 1, 33), got)
    once('Format Cells')
    d = again()
    r = d.Sheets.getByIndex(0).getCellRangeByName('A3')
    got = r.CharFontName, r.CharWeight, r.CharPosture.value, r.CharHeight, r.CharUnderline, r.CharStrikeout, r.createTextCursor().CharEscapement
    check('.xls keeps it', got[:6] == ('Times New Roman', 150, 'ITALIC', 14, 2, 1) and got[6] > 0, got)
    d.close(True)
    cells('A2:A4', 2)
    press('alt+n')
    ok()
    r = R('A3')
    got = r.CharFontName, r.CharWeight, r.CharPosture.value, r.CharHeight, r.CharUnderline, r.CharStrikeout, r.createTextCursor().CharEscapement
    check('Normal font takes all of it away', got == ('Arial', 100, 'NONE', 10, 0, 0, 0), got)
    cells('A2:A4', 2)
    press('alt+c', 'Down', 'Down', 'Down', 'Down', 'Right', 'Return')   # the list opens; Automatic, the first square, one down, one to the right
    ok()
    check('Color from the list, by keyboard', R('A3').CharColor == 0xFF6600, hex(R('A3').CharColor))


def width(b):
    return b.LineStyle, b.LineWidth


def border():
    new_table()
    cells('B2:D4', 3)
    press('alt+s', 'Right', 'alt+o', 'alt+s', 'Left', 'alt+i')      # Outline with the double line, Inside with the thin one
    ok()
    got = width(R('B2').TopBorder2), width(R('B2').LeftBorder2), width(R('D4').BottomBorder2), width(R('D4').RightBorder2), width(R('C3').TopBorder2), width(R('C3').LeftBorder2)
    check('Outline double, Inside thin', got == ((15, 86),) * 4 + ((0, 26),) * 2, got)
    once('Format Cells')
    d = again()
    s = d.Sheets.getByIndex(0)
    got = width(s.getCellRangeByName('B2').TopBorder2), width(s.getCellRangeByName('C3').BottomBorder2)
    check('.xls keeps it', got == ((15, 88), (0, 26)), got)
    d.close(True)
    cells('B2:D4', 3)
    press('alt+n')
    ok()
    got = [getattr(R(c), s + 'Border2').LineWidth for c in ('B2', 'C3', 'D4') for s in ('Top', 'Bottom', 'Left', 'Right')]
    check('None takes them away', not any(got), got)


def patterns():
    new_table()
    cells('B2:C2', 4)
    press('alt+c', 'Right', 'Down', 'Down')                         # the first square, then two rows down and one to the right
    ok()
    check('Cell shading', R('C2').CellBackColor not in (-1, 0), hex(R('C2').CellBackColor))
    once('Format Cells')
    was = R('C2').CellBackColor
    d = again()
    check('.xls keeps it', d.Sheets.getByIndex(0).getCellRangeByName('C2').CellBackColor == was, hex(was))
    d.close(True)


def protect():
    new_table()
    cells('B2:C2', 5)
    press('alt+l', 'alt+d')
    ok()
    p = R('C2').CellProtection
    check('Not locked, hidden', (p.IsLocked, p.IsFormulaHidden) == (False, True), (p.IsLocked, p.IsFormulaHidden))
    once('Format Cells')


def many():
    """cells that differ: what nobody touched stays different"""
    new_table()
    R('B2').CharWeight, R('B2').NumberFormat, R('C2').HoriJustify = 150.0, 10, uno.Enum('com.sun.star.table.CellHoriJustify', 'RIGHT')
    p = R('B2').CellProtection
    p.IsLocked = False
    R('B2').CellProtection = p
    um.clear()
    cells('B2:C2', 4)
    press('alt+c', 'Right')
    ok()
    got = R('B2').CharWeight, R('C2').CharWeight, R('B2').NumberFormat, R('C2').HoriJustify.value, R('B2').HoriJustify.value, R('B2').CellProtection.IsLocked, R('C2').CellProtection.IsLocked
    check('Cells that differ keep what was not touched', got == (150, 100, 10, 'RIGHT', 'STANDARD', False, True) and R('B2').CellBackColor == R('C2').CellBackColor != -1, got)
    new_table()
    two = doc.createInstance('com.sun.star.sheet.SheetCellRanges')
    two.addRangeAddresses((R('A2:A3').RangeAddress, R('D2:E2').RangeAddress), False)
    frame.Controller.select(two)
    frame.ContainerWindow.setFocus()
    run('.uno:FormatCellDialog')
    turn('cells', 2, 6)
    press('alt+o', 'ctrl+a')
    write('Bold')
    ok()
    got = [R(c).CharWeight for c in ('A2', 'A3', 'D2', 'E2', 'B2', 'A4')]
    check('Two ranges at once', got == [150, 150, 150, 150, 100, 100], got)
    once('Format Cells')


def style(s=None):
    return doc.StyleFamilies.getByName('PageStyles').getByName((s or sheet).PageStyle)


def setup(tab):
    choose('B2')
    run('.uno:PageFormatDialog')
    turn('page', tab, 4)


def page():
    new_table()
    other = doc.Sheets.getByIndex(1)
    setup(0)
    press('alt+l', 'alt+f', 'Tab', 'ctrl+a')
    write('2')
    press('Tab', 'ctrl+a')
    write('3')
    press('alt+z', 'Down', 'alt+r', 'ctrl+a')
    write('5')
    ok()
    st = style()
    got = st.IsLandscape, st.ScaleToPagesX, st.ScaleToPagesY, st.Width, st.Height, st.FirstPageNumber
    check('Landscape, 2 by 3 pages, Legal, from page 5', got == (True, 2, 3, 35560, 21590, 5), got)
    check('The other sheets keep their page', not style(other).IsLandscape and other.PageStyle != sheet.PageStyle, (other.PageStyle, sheet.PageStyle))
    once('Page Setup')
    d = again()
    s = d.StyleFamilies.getByName('PageStyles').getByName(d.Sheets.getByIndex(0).PageStyle)
    got = s.IsLandscape, s.ScaleToPagesX, s.ScaleToPagesY, s.Width, s.Height, s.FirstPageNumber
    check('.xls keeps it', got == (True, 2, 3, 35560, 21590, 5) or [abs(a - b) < 5 for a, b in zip(got, (1, 2, 3, 35560, 21590, 5))] == [True] * 6, got)
    d.close(True)
    um.undo()
    check('Page Setup: Undo', sheet.PageStyle == other.PageStyle and not style().IsLandscape, sheet.PageStyle)
    um.redo()
    st = style()
    got = st.IsLandscape, st.ScaleToPagesX, st.ScaleToPagesY, st.Width, st.Height, st.FirstPageNumber
    check('Page Setup: Redo', got == (True, 2, 3, 35560, 21590, 5), got)
    setup(0)
    press('alt+a', 'Tab', 'ctrl+a')
    write('75')
    press('alt+t')
    turn('page', 1, 4)
    for k, v in (('t', '1.5'), ('l', '2'), ('r', '0.5'), ('b', '1.25'), ('a', '0.75')):
        press('alt+' + k, 'ctrl+a')
        write(v)
    press('alt+z', 'alt+v')
    ok()
    st = style()
    got = st.IsLandscape, st.PageScale, st.ScaleToPagesX, st.LeftMargin, st.RightMargin, st.TopMargin, st.TopMargin + st.HeaderHeight, st.BottomMargin, st.CenterHorizontally, st.CenterVertically
    check('75 %, margins, centred', got == (False, 75, 0, 5080, 1270, 1905, 3810, 3175, True, True), got)


def texts(st, which='RightPageHeaderContent'):
    h = getattr(st, which)
    return [getattr(h, p + 'Text').String for p in ('Left', 'Center', 'Right')]


def header():
    new_table()
    setup(2)
    press('alt+a', 'Down', 'Down', 'alt+f', 'Down')
    ok()
    st = style()
    check('Header "Page 1 of ?", footer "Page 1"', st.HeaderIsOn and st.FooterIsOn and texts(st)[1].startswith('Page ') and ' of ' in texts(st)[1] and texts(st, 'RightPageFooterContent')[1].startswith('Page '),
          (texts(st), texts(st, 'RightPageFooterContent')))
    once('Page Setup')
    setup(2)
    press('alt+c')
    time.sleep(1)
    press('alt+l')
    write('Top')
    press('alt+r')
    write('&[Tab]&[Date]&[Time]')
    press('Tab', 'Return')
    time.sleep(1)
    ok()
    setup(2)                                                        # read and written once more: the fields stay fields
    press('alt+f', 'Down')
    ok()
    st = style()
    h = st.RightPageHeaderContent                                   # each part is kept: LibreOffice dies when one asks a field whose header is gone
    t = h.RightText
    lines_ = t.createEnumeration()
    first = lines_.nextElement()
    parts = first.createEnumeration()
    e = parts.nextElement()
    kinds = [e]
    while parts.hasMoreElements():
        kinds.append(parts.nextElement())
    check('Date and time stay fields', [k.TextPortionType for k in kinds] == ['TextField'] * 3, [k.String for k in kinds])
    check('Custom Header: a text at the left, the sheet\'s name at the right', texts(st)[0] == 'Top' and e.TextPortionType == 'TextField',
          texts(st))
    d = again()
    s = d.StyleFamilies.getByName('PageStyles').getByName(d.Sheets.getByIndex(0).PageStyle)
    check('.xls keeps it', texts(s)[0] == 'Top' and s.FooterIsOn, texts(s))
    d.close(True)
    um.undo(); um.undo(); um.undo()
    check('Header: Undo', not style().HeaderIsOn, sheet.PageStyle)


def sheet_():
    new_table()
    setup(3)
    press('alt+a', 'ctrl+a')
    write('A1:D4')
    press('alt+r', 'ctrl+a')
    write('$1:$1')
    press('alt+c', 'ctrl+a')
    write('$A:$A')
    press('alt+g', 'alt+l', 'alt+q', 'alt+m', 'Down', 'alt+v')
    ok()
    st, a = style(), sheet.getPrintAreas()
    got = (len(a), a and (a[0].EndColumn, a[0].EndRow), sheet.getPrintTitleRows(), sheet.getPrintTitleColumns(), st.PrintGrid, st.PrintHeaders, st.PrintCharts, st.PrintAnnotations, st.PrintDownFirst)
    check('Print area, titles, gridlines, headings, draft, comments, order', got == (1, (3, 3), True, True, True, True, False, True, False), got)
    once('Page Setup')
    um.undo()
    check('Sheet: Undo', not sheet.getPrintAreas() and not sheet.getPrintTitleRows() and not style().PrintGrid, sheet.getPrintAreas())
    setup(3)
    press('alt+a', 'ctrl+a')
    write('nonsense')
    press('Return'); time.sleep(0.6); press('Return', 'Escape'); time.sleep(0.6)
    check('A print area that is none is refused', not sheet.getPrintAreas())


def sizes():
    new_table()
    choose('B2:C3')
    run('.uno:RowHeight')
    write('30')
    ok()
    got = [sheet.Rows.getByIndex(i).Height for i in range(1, 4)]
    check('Row Height 30 points', got[:2] == [1058, 1058] and got[2] < 600, got)
    once('Row Height')
    um.undo()
    choose('B2:C3')
    run('.uno:ColumnWidth')
    write('20')
    ok()
    got = [round(sheet.Columns.getByIndex(i).Width * 96 / 2540) for i in range(1, 4)]
    check('Column Width 20 characters = 145 pixels', got[:2] == [145, 145] and got[2] == 64, got)
    once('Column Width')
    run('.uno:ColumnWidth')
    write('300')
    press('Return'); time.sleep(0.6); press('Return', 'Escape'); time.sleep(0.6)
    check('300 characters are refused', round(sheet.Columns.getByIndex(1).Width * 96 / 2540) == 145)
    choose('B2')
    run('.uno:RowHeight')
    write('0')
    ok()
    check('Row Height 0 hides', not sheet.Rows.getByIndex(1).IsVisible)
    um.undo()
    check('Row Height 0: Undo', sheet.Rows.getByIndex(1).IsVisible)


def standard():
    new_table()
    sheet.Columns.getByIndex(1).Width = 5000
    um.clear()
    choose('A1')
    run('paneless.office:StandardWidth')
    write('12')
    ok(1)
    got = [round(sheet.Columns.getByIndex(i).Width * 96 / 2540) for i in (0, 1, 2, 100, 1000)]
    check('Standard Width 12, not for the column with a width of its own', got == [89, 189, 89, 89, 89], got)
    check('Standard Width: one step of Undo', um.getAllUndoActionTitles() == ('Standard Width',), um.getAllUndoActionTitles())
    um.undo()
    check('Standard Width: Undo', round(sheet.Columns.getByIndex(50).Width * 96 / 2540) == 64)


def styles():
    new_table()
    fam = doc.StyleFamilies.getByName('CellStyles')
    for n in ('Percent', 'Mine'):
        if fam.hasByName(n):
            fam.removeByName(n)
    choose('B2')
    run('.uno:DesignerDialog')
    press('ctrl+a')
    write('Percent')
    ok()
    check('Style Percent', R('B2').CellStyle == 'Percent' and R('B2').String == '700%', (R('B2').CellStyle, R('B2').String))
    once('Style')
    um.undo()
    check('Style: Undo', R('B2').CellStyle == 'Default' and R('B2').String == '7', (R('B2').CellStyle, R('B2').String))
    choose('B3')
    run('.uno:DesignerDialog')
    press('ctrl+a')
    write('Mine')
    press('alt+m')
    time.sleep(1.3)
    turn('style', 2, 6)
    press('alt+o', 'ctrl+a')
    write('Bold')
    ok()
    ok()
    check('A new style through Modify', R('B3').CellStyle == 'Mine' and R('B3').CharWeight == 150, (R('B3').CellStyle, R('B3').CharWeight))
    d = again()
    c = d.Sheets.getByIndex(0).getCellRangeByName('B3')
    check('.xls keeps it', c.CellStyle == 'Mine' and c.CharWeight == 150, (c.CellStyle, c.CharWeight))
    d.close(True)
    R('B3').CharWeight = 100.0
    choose('B3')
    run('.uno:DesignerDialog')
    press('alt+d'); time.sleep(0.5); press('Return')
    time.sleep(1)
    check('Delete: the cells go back to Normal', R('B3').CellStyle == 'Default' and not fam.hasByName('Mine'), R('B3').CellStyle)


front['style'] = 0


def auto():
    new_table()
    choose('B2')
    run('.uno:AutoFormat')
    press('Down')                                                   # Classic 2
    ok(0.4)
    got = R('A1').CellBackColor, R('A3').CellBackColor, R('B1').CharColor, R('E1').CharWeight, R('B1').HoriJustify.value, R('B3').CellBackColor, width(R('C5').TopBorder2)
    check('AutoFormat Classic 2 for the table around the cell', got == (0x800080, 0xC0C0C0, 0xFFFFFF, 150, 'CENTER', -1, (0, 26)), got)
    once('AutoFormat')
    d = again()
    s = d.Sheets.getByIndex(0)
    check('.xls keeps it', s.getCellRangeByName('A1').CellBackColor == 0x800080 and s.getCellRangeByName('A5').CharColor == 0x80, hex(s.getCellRangeByName('A5').CharColor))
    d.close(True)
    um.undo()
    check('AutoFormat: Undo', R('A1').CellBackColor == -1 and R('E1').CharWeight == 100)
    choose('B2')
    run('.uno:AutoFormat')
    press('Down', 'Down', 'alt+o', 'alt+n')                         # Accounting 1 without the number formats
    press('Return')
    time.sleep(1.6)
    check('Options: no number formats', R('B2').String == '7' and R('B1').CharPosture.value == 'ITALIC', (R('B2').String, R('B1').CharPosture.value))
    run('.uno:AutoFormat')
    press('End' if False else 'Down', *['Down'] * 7)                # None
    ok(0.4)
    check('None takes the format away', R('B1').CharPosture.value == 'NONE' and not R('A1').BottomBorder2.LineWidth, R('B1').CharPosture.value)


def enabled(cmd):
    """what the menu would show"""
    import unohelper
    from com.sun.star.frame import XStatusListener
    from com.sun.star.util import URL
    got = []

    class Ear(unohelper.Base, XStatusListener):
        def statusChanged(self, e):
            got.append(e.IsEnabled)

        def disposing(self, e):
            pass
    u = URL()
    u.Complete = cmd
    u = new('com.sun.star.util.URLTransformer').parseStrict(u)[1]
    d, ear = frame.queryDispatch(u, '', 0), Ear()
    if d is None:
        return False
    d.addStatusListener(ear, u)
    time.sleep(0.3)
    d.removeStatusListener(ear, u)
    return bool(got and got[-1])


def locked():
    """a protected sheet: nothing here may change it, greyed in the menu and refused when asked for by other ways"""
    new_table()
    all_ = ('.uno:FormatCellDialog', '.uno:RowHeight', '.uno:ColumnWidth', '.uno:AutoFormat', '.uno:DesignerDialog', 'paneless.office:StandardWidth')
    choose('B2')
    check('not protected: all commands enabled', all(enabled(c) for c in all_), [c for c in all_ if not enabled(c)])
    sheet.protect('')
    try:
        look = lambda: (R('B2').Rows.Height, R('B2').Columns.Width, sheet.Columns.getByIndex(50).Width, R('B1').CharWeight, um.getAllUndoActionTitles())
        before = look()
        check('protected: all commands greyed', not any(enabled(c) for c in all_), [c for c in all_ if enabled(c)])
        check('protected: Page Setup stays', enabled('.uno:PageFormatDialog'))
        for c in all_:
            old = focus()
            new('com.sun.star.frame.DispatchHelper').executeDispatch(frame, c, '', 0, ())
            time.sleep(1.2)
            check('protected: %s opens nothing' % c, focus() == old)
        check('protected: nothing has changed', look() == before, (before, look()))
    finally:
        sheet.unprotect('')
    choose('B2')
    run('.uno:RowHeight')
    write('30')
    ok(1)
    check('protection off: Row Height works again', abs(R('B2').Rows.Height - 1058) < 30, R('B2').Rows.Height)


for s in steps:
    try:
        globals()[{'sheet': 'sheet_'}.get(s, s)]()
    except Exception as e:
        check(s, False, '%s %s, line %s' % (type(e).__name__, e, e.__traceback__.tb_next.tb_lineno))
new_table()
sys.exit(1 if bad else 0)
