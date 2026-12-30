#!/usr/bin/python3
"""The boxes of PowerPoint's Format menu and Insert > Symbol, worked by the keyboard (XTEST), every result asked from the presentation.
In a throw-away machine, as the user, with a new PowerPoint and nothing else on the screen:
  paneless-office powerpnt --impress --norestore --accept='pipe,name=probe;urp'
  ppt-format.py [STEP ...]     one line for each check; exit code 1 if one failed
"""
import ctypes
import sys
import time

import uno
import unohelper
from com.sun.star.frame import XStatusListener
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
ctrl = frame.Controller
doc = ctrl.Model
um = doc.UndoManager
STEPS = ['cancel', 'cancel2', 'names', 'font', 'word', 'spacing', 'bullets', 'case', 'replace', 'layout', 'symbol', 'back', 'colors', 'shape', 'picture', 'table', 'fills', 'rest', 'inside', 'design', 'saved']
bad = 0

X, T = ctypes.CDLL('libX11.so.6'), ctypes.CDLL('libXtst.so.6')
X.XOpenDisplay.restype = ctypes.c_void_p
X.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
X.XFlush.argtypes = [ctypes.c_void_p]
X.XStringToKeysym.restype = ctypes.c_ulong
T.XTestFakeKeyEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
D = X.XOpenDisplay(None)
LAYOUT, BULLETS, FONT, SPACING = '.uno:AssignLayout?WhatLayout:long=1', '.uno:OutlineBullet', '.uno:FontDialog', '.uno:ParagraphDialog'
OWN = 'paneless.office:PptFormat?'


def key(name, down=None):
    c = X.XKeysymToKeycode(D, X.XStringToKeysym(name.encode()))
    for d in ((1, 0) if down is None else (down,)):
        T.XTestFakeKeyEvent(D, c, d, 0)
    X.XFlush(D)
    time.sleep(0.04)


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
        if c.isupper():
            key('Shift_L', 1)
        key({' ': 'space', '-': 'minus', '.': 'period'}.get(c, c))
        if c.isupper():
            key('Shift_L', 0)
    time.sleep(0.2)


def check(what, good, more=''):
    global bad
    bad += not good
    print('%-4s %s%s' % ('ok' if good else 'FAIL', what, '' if good else '   ' + repr(more)), flush=True)


def run(cmd):
    new('com.sun.star.frame.DispatchHelper').executeDispatch(frame, cmd, '', 0, ())
    time.sleep(1.4)


def close(k='Return'):
    press(k)
    time.sleep(0.9)


def slide():
    """a new first slide with a title and three points; what was there is gone"""
    press('Escape')
    pages = doc.DrawPages
    s = pages.insertNewByIndex(pages.Count - 1)
    ctrl.setCurrentPage(s)
    for i in range(pages.Count - 1, -1, -1):
        if pages.getByIndex(i) != s:
            pages.remove(pages.getByIndex(i))
    time.sleep(0.3)
    run(LAYOUT)
    t, o = s.getByIndex(0), s.getByIndex(1)
    t.String, o.String = 'Hello brave World', 'First point\nSecond point is longer\nThird'
    um.clear()
    frame.ContainerWindow.setFocus()
    time.sleep(0.3)
    return s, t, o


def paras(t):
    e, out = t.createEnumeration(), []
    while e.hasMoreElements():
        out.append(e.nextElement())
    return out


def runs(t, *names):
    """[(text, values)] of every piece of the text"""
    return [(q.String,) + tuple(getattr(q, n) for n in names) for p in paras(t) for q in paras(p)]


def rule(p):
    if not p.NumberingIsNumber or p.NumberingLevel is None or p.NumberingLevel < 0:
        return None
    return {x.Name: x.Value for x in p.NumberingRules.getByIndex(p.NumberingLevel)}


def undone(what, title, before, now):
    check(what + ': one line in the Undo list', list(um.getAllUndoActionTitles()) == [title], um.getAllUndoActionTitles())
    um.undo()
    check(what + ': Undo', now() == before, (now(), before))


LOOK = ('CharFontName', 'CharHeight', 'CharWeight', 'CharUnderline', 'CharShadowed', 'CharRelief', 'CharEscapement', 'CharColor')


def cancel():
    s, t, o = slide()
    ctrl.select(o)
    now = lambda: (runs(o, *LOOK), [(p.ParaLineSpacing.Height, p.ParaTopMargin, str(rule(p))) for p in paras(o)], um.getAllUndoActionTitles())
    was = now()
    for name, cmd, keys in (('Font', FONT, ['alt+u', 'alt+a']), ('Font, Preview', FONT, ['alt+u', 'alt+p']), ('Line Spacing', SPACING, ['2']), ('Bullets and Numbering', BULLETS, ['ctrl+Tab', 'Right']),
                            ('Change Case', OWN + 'Case', ['alt+u'])):
        run(cmd)
        press(*keys)
        time.sleep(0.4)
        if 'Preview' in name:
            check('Preview shows the font on the slide', all(q[4] == 1 for q in runs(o, *LOOK)), runs(o, *LOOK))
        close('Escape')
        check(name + ': Esc changes nothing', now() == was, (now(), was))


def font():
    s, t, o = slide()
    ctrl.select(t)
    now = lambda: runs(t, *LOOK)
    was = now()
    run(FONT)
    write('Verdana')
    press('Tab', 'Tab'); write('Bold')
    press('alt+s'); write('32')
    press('alt+u', 'alt+a', 'alt+e', 'alt+p')
    time.sleep(0.6)
    close()
    n = now()
    check('Font: Verdana Bold 32, underlined, shadow, emboss', [x[:7] for x in n] == [('Hello brave World', 'Verdana', 32.0, 150.0, 1, True, 1)], n)
    undone('Font', 'Font', was, now)
    run(FONT)
    press('alt+b')
    close()
    check('Font: Subscript lowers the text by a quarter', now()[0][7] == -25, now())
    um.undo()


def edit(shape, *keys):
    ctrl.select(shape)
    press('F2', 'ctrl+Home', *keys)
    time.sleep(0.3)


def word():
    s, t, o = slide()
    now = lambda: runs(t, 'CharHeight', 'CharUnderline')
    was = now()
    edit(t, 'ctrl+Right', 'Right')                              # the pointer stands in "brave"
    run(FONT)
    press('alt+u')
    close()
    check('Font with the pointer in a word changes that word', now() == [('Hello ', 44.0, 0), ('brave', 44.0, 1), (' World', 44.0, 0)], now())
    write('x')
    press('Escape')
    check('and the pointer is where it was', t.String == 'Hello bxrave World', t.String)
    s, t, o = slide()
    edit(t, 'shift+Right', 'shift+Right')
    run(FONT)
    press('alt+s'); write('60')
    close()
    press('Escape')
    check('Font for the two letters that are marked', now() == [('He', 60.0, 0), ('llo brave World', 44.0, 0)], now())
    undone('Font for a part', 'Font', was, now)


def spacing():
    s, t, o = slide()
    ctrl.select(o)
    now = lambda: [(p.ParaLineSpacing.Mode, p.ParaLineSpacing.Height, p.ParaTopMargin, p.ParaBottomMargin) for p in paras(o)]
    was, h = now(), paras(o)[0].CharHeight
    run(SPACING)
    write('1.5')
    press('alt+b', 'Tab', 'l', 'alt+b'); write('0.5')
    press('alt+a', 'Tab', 'p', 'alt+a'); write('6')
    close()
    want = (0, 150, round(h * 1.2 * .5 * 2540 / 72), round(6 * 2540 / 72))
    check('Line Spacing: 1.5 lines, 0.5 lines before, 6 points after', all(max(abs(a - b) for a, b in zip(x, want)) <= 2 for x in now()), (now(), want))
    undone('Line Spacing', 'Line Spacing', was, now)
    edit(o, 'Down')
    run(SPACING)
    write('2')
    close()
    press('Escape')
    check('Line Spacing with the pointer in the second point', [x[1] for x in now()] == [was[0][1], 200, was[2][1]], now())
    um.undo()


def bullets():
    s, t, o = slide()
    ctrl.select(o)
    look = lambda p: (lambda r: r and (r['NumberingType'], r['BulletChar'] if r['NumberingType'] == 6 else r['Suffix'], r['BulletRelSize'], r['StartWith']))(rule(p))
    now = lambda: [look(p) for p in paras(o)]
    was = now()
    run(BULLETS)
    press('ctrl+Tab', 'Right', 'Right')
    close()
    check('Numbered: the second field, 1)', now() == [(4, ')', 100, 1)] * 3, now())
    undone('Bullets and Numbering', 'Bullets and Numbering', was, now)
    edit(o, 'Down')
    run(BULLETS)
    press('ctrl+Tab', 'Right', 'alt+t'); write('3')
    close()
    press('Escape')
    check('a number for the second point only, from 3', now()[0] == was[0] and now()[2] == was[2] and now()[1] == (4, '.', 100, 3), now())
    um.undo()


def case():
    s, t, o = slide()
    ctrl.select(t)
    now = lambda: t.String
    for k, want in (('u', 'HELLO BRAVE WORLD'), ('l', 'hello brave world'), ('s', 'Hello brave world'), ('t', 'Hello Brave World'), ('g', 'hELLO BRAVE wORLD')):
        run(OWN + 'Case')
        press('alt+' + k)
        close()
        check('Change Case: ' + want, now() == want, now())
        um.undo()
        check('Change Case: Undo', now() == 'Hello brave World', now())


def replace():
    s, t, o = slide()
    ctrl.select(t)
    look = lambda: (t.CharFontName, o.CharFontName)
    was = look()
    run(OWN + 'ReplaceFont')
    press('alt+w', 'v')
    press('alt+r'); time.sleep(1)
    check('Replace Font: the title and the text are Verdana', look() == ('Verdana', 'Verdana'), look())
    close('Escape')
    undone('Replace Font', 'Replace Fonts', was, look)


def layout():
    s, t, o = slide()
    ctrl.select(None)
    run(OWN + 'Layout')
    press('Right')
    close()
    check('Slide Layout: 2 Column Text', s.Layout == 3 and s.Count == 3, (s.Layout, s.Count))
    um.undo()
    check('Slide Layout: Undo', s.Layout == 1, s.Layout)
    s, t, o = slide()
    p = t.Position; x = p.X; p.X += 3000; t.Position = p
    um.clear()
    run(OWN + 'Layout')
    close()
    check('Slide Layout: Reapply puts the title back to its place', t.Position.X == x, (t.Position.X, x))


def symbol():
    s, t, o = slide()
    edit(t, 'Right')
    run('.uno:InsertSymbol')
    press('Tab', 'Tab', 'Right', 'Right', 'Return')
    time.sleep(0.5)
    press('Right', 'Return')
    time.sleep(0.5)
    close('Escape')
    press('Escape')
    check('Symbol: two signs at the pointer', t.String == 'H"#ello brave World', t.String)


def back():
    s, t, o = slide()
    look = lambda: (s.Background and (s.Background.FillStyle.value, s.Background.FillColor), s.IsBackgroundObjectsVisible)
    was = look()
    run(OWN + 'Background')
    press('space', 'Down', 'Down', 'Right', 'Right', 'Right', 'Return', 'alt+g')
    press('alt+a'); time.sleep(1)
    check('Background: a colour of the scheme for this slide, without the graphics of the master', look()[0] and look()[0][0] == 'SOLID' and not look()[1], look())
    undone('Background', 'Background', was, look)
    run(OWN + 'Background')
    press('space', 'f'); time.sleep(1)               # Fill Effects: two colours from corner to corner
    press('alt+t', 'alt+u', 'Return'); time.sleep(0.8)
    press('alt+t'); time.sleep(1)
    st = doc.StyleFamilies.getByName(s.MasterPage.Name).getByName('background')
    check('Background, Fill Effects, Apply to All: the shading is in the master', st.FillStyle.value == 'GRADIENT' and st.FillGradient.Angle == 450, (st.FillStyle.value, st.FillGradient.Angle))
    um.undo()
    check('Background, Apply to All: Undo', st.FillStyle.value != 'GRADIENT', st.FillStyle.value)


def colors():
    s, t, o = slide()
    fam = doc.StyleFamilies.getByName(s.MasterPage.Name)
    look = lambda: (fam.getByName('background').FillStyle.value, fam.getByName('background').FillColor, fam.getByName('title').CharColor, fam.getByName('outline1').CharColor, t.CharColor)
    was = look()
    run('.uno:ThemeDialog')
    press('Right', 'Right', 'Return'); time.sleep(1)
    check('Color Scheme, the next one for all slides: background, title and text', look() == ('SOLID', 0x0000FF, 0xFFFF00, 0xFFFFFF, 0xFFFF00), look())
    undone('Color Scheme', 'Color Scheme', was, look)
    run('.uno:ThemeDialog')
    press('Right', 'Right', 'alt+a'); time.sleep(1)
    check('Color Scheme for this slide only', look()[:4] == was[:4] and t.CharColor == 0xFFFF00 and s.Background.FillColor == 0x0000FF, (look(), t.CharColor))
    um.undo()
    check('Color Scheme for this slide: Undo', look() == was and s.Background is None, look())


def add(s, kind, x, y, w, h):
    o = doc.createInstance('com.sun.star.drawing.' + kind)
    s.add(o)
    p, z = uno.createUnoStruct('com.sun.star.awt.Point'), uno.createUnoStruct('com.sun.star.awt.Size')
    p.X, p.Y, z.Width, z.Height = x, y, w, h
    o.Size, o.Position = z, p
    um.clear()
    return o


def shape():
    s, t, o = slide()
    b = add(s, 'RectangleShape', 2540, 2540, 5080, 2540)
    ctrl.select(b)
    look = lambda: (b.FillStyle.value, b.FillTransparence, b.LineStyle.value, round(b.LineWidth / 35.28, 1), b.Position.X, b.Position.Y, b.Size.Width, b.Size.Height, b.RotateAngle, b.TextVerticalAdjust.value,
                    b.TextLeftDistance, b.Description)
    was = look()
    run('.uno:FormatArea')
    press('space', 'Down', 'Return', 'alt+t', 'alt+w'); write('3')
    press('ctrl+Tab'); write('2')                           # Size: height
    press('alt+t'); write('90')
    press('ctrl+Tab'); write('1.5')                         # Position
    press('ctrl+Tab', 'alt+a', 'b', 'alt+l'); write('0.5')  # Text Box
    press('ctrl+Tab'); write('a box'); press('Tab')          # Web
    close()
    n = look()
    check('Format AutoShape: No Fill, half transparent, 3 pt', n[:4] == ('NONE', 50, 'SOLID', 3.0), n)
    check('Size 2" high, turned by 90 degrees to the right', n[8] == 27000 and abs(b.Size.Height - 5080) < 60 or abs(b.Size.Width - 5080) < 60, n)
    check('Text Box: bottom, 0.5" at the left; Web: the text', n[9:] == ('BOTTOM', 1270, 'a box'), n)
    undone('Format AutoShape', 'Format AutoShape', was, look)
    l = add(s, 'LineShape', 2540, 10000, 5000, 0)
    ctrl.select(l)
    run('.uno:FormatLine')
    press(*['Tab'] * 5); press('space', 'Down', 'Right', 'Return')
    close()
    check('Arrows: a line with a head', bool(l.LineStartName or l.LineEndName), (l.LineStartName, l.LineEndName, l.LineStyle.value, l.LineDashName))
    um.undo()
    check('Arrows: Undo', not (l.LineStartName or l.LineEndName), (l.LineStartName, l.LineEndName))


def picture():
    s, t, o = slide()
    b = add(s, 'GraphicObjectShape', 2540, 2540, 5080, 5080)
    pv = PropertyValue(); pv.Name, pv.Value = 'URL', 'file:///usr/share/pixmaps/' + PIC
    b.Graphic = new('com.sun.star.graphic.GraphicProvider').queryGraphic((pv,))
    um.clear()
    ctrl.select(b)
    look = lambda: (b.GraphicCrop.Left, b.AdjustLuminance, b.GraphicColorMode.value, b.Size.Width)
    was = look()
    run('.uno:FormatArea')
    press('ctrl+Tab', 'ctrl+Tab', 'ctrl+Tab', 'alt+l'); write('0.1')
    press('alt+c', 'g', 'alt+n'); press('Tab'); write('70')
    close()
    check('Format Picture: 0.1" off the left side, grey, 70 % bright', look()[:3] == (254, 40, 'GREYS') and look()[3] < was[3], look())
    undone('Format Picture', 'Format Picture', was, look)
    run(OWN + 'Object')                                     # Format > Picture... opens the page Picture itself
    press('alt+l'); write('0.2')
    close()
    check('Format > Picture opens on its page', look()[0] == 508, look())


PIC = next((x for x in sorted(__import__('os').listdir('/usr/share/pixmaps')) if x.endswith('.png')), '')


def table():
    s, t, o = slide()
    b = add(s, 'TableShape', 2540, 6000, 12000, 4000)
    b.Model.Columns.insertByIndex(0, 1); b.Model.Rows.insertByIndex(0, 1)
    um.clear()
    ctrl.select(b)
    c = b.Model.getCellByPosition(0, 0)
    look = lambda: (c.FillStyle.value, c.TextVerticalAdjust.value, c.TextLeftDistance, c.TopBorder.OuterLineWidth)
    was = look()
    run('.uno:FormatArea')
    press('ctrl+Tab', 'alt+t', 'ctrl+Tab', 'alt+a', 'm', 'alt+l'); write('0.3')
    close()
    check('Format Table: middle, 0.3" at the left, half transparent', look()[1:3] == ('CENTER', 762) and c.FillTransparence == 50, (look(), c.FillTransparence))
    undone('Format Table', 'Format Table', was, look)


def design():
    s, t, o = slide()
    m = s.MasterPage
    look = lambda: (m.Name, m.Count, t.CharFontName, t.Position.X, doc.StyleFamilies.getByName(m.Name).getByName('background').FillStyle.value)
    was = look()
    for name in ('Candy', 'Vivid'):
        before = look()
        run('.uno:PresentationLayout')
        time.sleep(1.5)
        press('alt+n'); write(name + '.otp')
        press('Return'); time.sleep(4)
        now = look()
        check('Apply Design Template: ' + name, now[0] == name and now != before, now)
        check('one line in the Undo list', um.getAllUndoActionTitles()[:1] == ('Apply Design Template',), um.getAllUndoActionTitles())
        for _ in range(3):
            um.undo(); a = look(); um.redo(); b = look()
        check('Undo and Redo, three times', a == before and b == now, (a, b))
    um.undo(); um.undo()
    check('Apply Design Template: Undo of both', look() == was, (look(), was))


def saved():
    """what the boxes made is still there in a .ppt file that is opened again"""
    s, t, o = slide()
    b = add(s, 'RectangleShape', 2540, 9000, 5080, 2540)
    b.String = 'box'
    ctrl.select(b)
    run('.uno:FormatArea')
    press('alt+w'); write('3'); press('ctrl+Tab', 'alt+t'); write('30'); press('ctrl+Tab', 'ctrl+Tab', 'alt+a', 'b')
    close()
    ctrl.select(t)
    run('.uno:FontDialog')
    press('alt+f'); write('Verdana'); press('alt+s'); write('28')
    close()
    ctrl.select(o)
    run(OWN + 'LineSpacing')
    write('1.5')
    close()
    run('.uno:OutlineBullet')
    press('Right', 'Right')
    close()
    ctrl.select(None)
    run(OWN + 'Background')
    press('space', 'Down', 'Down', 'Right', 'Right', 'Right', 'Return')
    press('alt+a'); time.sleep(1)
    url = 'file:///tmp/ppt-format-test.ppt'
    a, h = PropertyValue(), PropertyValue()
    a.Name, a.Value, h.Name, h.Value = 'FilterName', 'MS PowerPoint 97', 'Hidden', True
    doc.storeToURL(url, (a,))
    d = new('com.sun.star.frame.Desktop').loadComponentFromURL(url, '_blank', 0, (h,))
    try:
        p = d.DrawPages.getByIndex(0)
        ss = [p.getByIndex(i) for i in range(p.Count)]
        T, O, B = ss[0], ss[1], ss[-1]
        q = paras(O)[1]                                     # LibreOffice writes 150 % as 139, and in a text's first paragraph never more than 100 %
        check('.ppt: Font', runs(T, 'CharFontName', 'CharHeight') == [('Hello brave World', 'Verdana', 28.0)], runs(T, 'CharFontName', 'CharHeight'))
        check('.ppt: line spacing and bullet', 130 < q.ParaLineSpacing.Height <= 150 and q.NumberingIsNumber, (q.ParaLineSpacing.Height, q.NumberingLevel, q.NumberingIsNumber))
        check('.ppt: line, turned object, anchor', abs(B.LineWidth - 106) < 3 and abs(B.RotateAngle - 33000) < 20 and B.TextVerticalAdjust.value == 'BOTTOM', (B.LineWidth, B.RotateAngle, B.TextVerticalAdjust.value))
        check('.ppt: Background', p.Background is not None and p.Background.FillStyle.value == 'SOLID' and p.Background.FillColor == s.Background.FillColor, p.Background and hex(p.Background.FillColor))
    finally:
        d.close(True)
        __import__('os').remove('/tmp/ppt-format-test.ppt')


def cancel2():
    """the boxes for objects and slides: Preview shows it, Esc takes it back and leaves nothing in the Undo list"""
    s, t, o = slide()
    b = add(s, 'RectangleShape', 2540, 9000, 5080, 2540)
    fam = doc.StyleFamilies.getByName(s.MasterPage.Name)
    look = lambda: (b.FillStyle.value, b.LineWidth, b.RotateAngle, s.Background and s.Background.FillColor, t.CharColor, s.Layout, t.String, fam.getByName('background').FillColor, t.CharFontName, s.MasterPage.Name)
    was = look()
    seen = {}

    def tried(name, cmd, keys, obj=None, shown=False):
        ctrl.select(obj)
        run(cmd)
        press(*keys)
        if shown:
            press('alt+' + shown); time.sleep(1)
            check(name + ': Preview shows it', look() != was, look())
        close('Escape')
        check(name + ': Esc changes nothing', look() == was and not um.getAllUndoActionTitles(), (look(), um.getAllUndoActionTitles()))
    tried('Format AutoShape', '.uno:FormatArea', ['space', 'Down', 'Return'], b, 'p')
    tried('Background', OWN + 'Background', ['space', 'Down', 'Down', 'Right', 'Right', 'Right', 'Return'], None, 'p')
    tried('Color Scheme', '.uno:ThemeDialog', ['Right', 'Right'], None, 'p')
    tried('Slide Layout', OWN + 'Layout', ['Right', 'Down'])
    tried('Replace Font', OWN + 'ReplaceFont', ['alt+w', 'v'])
    tried('Apply Design Template', '.uno:PresentationLayout', [])
    edit(t, 'Right')                                        # Symbol is grey until a text is open, as in PowerPoint
    run('.uno:InsertSymbol'); press('Tab', 'Tab', 'Right'); close('Escape'); press('Escape')
    check('Symbol: Esc changes nothing', look() == was and not um.getAllUndoActionTitles(), (look(), um.getAllUndoActionTitles()))


def inside():
    """an open text, a table's cell, a group, the master"""
    s, t, o = slide()
    edit(t, 'Right')
    run('.uno:FormatArea')
    press('ctrl+Tab', 'alt+t'); write('10')
    close()
    press('x', 'Escape')
    check('Format with an open text: the object turns, the pointer stays', t.RotateAngle == 35000 and t.String == 'Hxello brave World', (t.RotateAngle, t.String))
    s, t, o = slide()
    b = add(s, 'TableShape', 2540, 9000, 12000, 4000)
    b.Model.Columns.insertByIndex(0, 1)
    c = b.Model.getCellByPosition(1, 0); c.setString('cell one\ncell two')

    def cells(*names):                                      # never ask a cell for its paragraphs: LibreOffice ends
        k, out = c.createTextCursor(), []
        k.gotoStart(False); k.gotoEnd(True)
        return [k.String] + [getattr(k, n) for n in names]
    um.clear()
    ctrl.select(b)
    was = cells('CharHeight')
    run('.uno:FontDialog')
    press('alt+s'); write('30')
    close()
    check('Font for a table', cells('CharHeight') == ['cell one\ncell two', 30.0], cells('CharHeight'))
    um.undo()
    check('Font for a table: Undo', cells('CharHeight') == was, cells('CharHeight'))
    run(OWN + 'Case')
    press('alt+u')
    close()
    check('Change Case for a table', cells() == ['CELL ONE\nCELL TWO'], cells())
    um.undo()
    check('Change Case for a table: Undo', cells() == ['cell one\ncell two'], cells())
    run('.uno:OutlineBullet')
    press('Right', 'Right')
    close()
    check('Bullets for a table', cells('NumberingLevel')[1] == 0, cells('NumberingLevel'))
    um.undo()
    a, b = add(s, 'RectangleShape', 1000, 9000, 2000, 2000), add(s, 'EllipseShape', 5000, 9000, 2000, 2000)
    col = new('com.sun.star.drawing.ShapeCollection'); col.add(a); col.add(b)
    g = s.group(col)
    um.clear()
    ctrl.select(g)
    x = g.Size.Width
    run('.uno:FormatArea')
    press('alt+w'); write('4'); press('ctrl+Tab', 'alt+h'); write('200')
    close()
    ms = [g.getByIndex(i) for i in range(2)]
    check('Format a group: every line 4 pt, 200 % high', [round(m.LineWidth / 35.28) for m in ms] == [4, 4], [(m.LineWidth, m.Size.Height) for m in ms])
    um.undo()
    check('Format a group: Undo', [m.LineWidth for m in ms] == [0, 0] and abs(g.Size.Width - x) < 5, [(m.LineWidth, m.Size.Height) for m in ms])
    ctrl.IsMasterPageMode = True
    time.sleep(1)
    try:
        m = ctrl.CurrentPage
        st = doc.StyleFamilies.getByName(m.Name).getByName('title')
        was = st.CharHeight
        ctrl.select(m.getByIndex(0))
        run('.uno:FontDialog')
        press('alt+s'); write('60')
        close()
        check("Font in the master: the title of every slide", st.CharHeight == 60 and t.CharHeight == 60, (st.CharHeight, t.CharHeight))
        um.undo()
        check('Font in the master: Undo', st.CharHeight == was, st.CharHeight)
    finally:
        ctrl.IsMasterPageMode = False


class Hears(unohelper.Base, XStatusListener):
    def statusChanged(self, e):
        self.got = e.IsEnabled, e.State

    def disposing(self, _e):
        pass


def names():
    """the menu's last line is named after what is selected, and greyed without anything"""
    s, t, o = slide()
    b = add(s, 'RectangleShape', 2540, 9000, 5080, 2540)
    x = add(s, 'TextShape', 2540, 12000, 5080, 1000); x.String = 'free'

    def asked(name):
        u = uno.createUnoStruct('com.sun.star.util.URL'); u.Complete = OWN + name
        u = new('com.sun.star.util.URLTransformer').parseStrict(u)[1]
        h = Hears(); d = frame.queryDispatch(u, '', 0)
        d.addStatusListener(h, u); time.sleep(0.2); d.removeStatusListener(h, u)
        return h.got
    out = []
    for obj in (None, t, b, x):
        ctrl.select(obj)
        out.append(asked('Object'))
    check('Format > last line', out == [(False, 'Aut~oShape...'), (True, 'Pla~ceholder...'), (True, 'Aut~oShape...'), (True, 'Text B~ox...')], out)
    ctrl.select(b)
    run(OWN + 'Object')
    press('alt+w'); write('5')
    close()
    check('Format > AutoShape opens the box', round(b.LineWidth / 35.28) == 5, b.LineWidth)


def fills():
    """Fill Effects' other pages, one colour, a preset, and Colors"""
    s, t, o = slide()
    b = add(s, 'RectangleShape', 2540, 9000, 5080, 2540)
    look = lambda: (b.FillStyle.value, b.FillBitmapName, b.FillBitmapMode.value, b.FillColor, [round(x.StopOffset, 2) for x in b.FillGradient.ColorStops], b.FillGradient.StartColor, b.FillGradient.EndColor)

    def fill(name, keys, good):
        ctrl.select(b)
        um.clear()
        was = look()
        run('.uno:FormatArea')
        press('space', 'f'); time.sleep(1)
        press(*keys)
        press('Return'); time.sleep(0.8)
        close()
        check(name, good(look()), look())
        undone(name, 'Format AutoShape', was, look)
    fill('Texture: the second one', ['ctrl+Tab', 'alt+t', 'Home', 'Right'], lambda x: x[0] == 'BITMAP' and x[1] and x[2] == 'REPEAT')
    fill('Pattern', ['ctrl+Tab', 'ctrl+Tab', 'alt+t', 'Home', 'Down'], lambda x: x[0] == 'BITMAP' and x[1] and x[2] == 'REPEAT')
    fill('Gradient: one colour', ['alt+o', 'alt+s', 'Right'], lambda x: x[0] == 'GRADIENT' and x[5] != x[6])
    fill('Gradient: a preset', ['alt+r'], lambda x: x[0] == 'GRADIENT' and len(x[4]) > 2)
    ctrl.select(b)
    was = look()
    run('.uno:FormatArea')
    press('space', 'm'); time.sleep(1)
    press('alt+c', 'Home', 'Right', 'Return'); time.sleep(0.6)
    close()
    check('Colors: another colour', b.FillStyle.value == 'SOLID' and b.FillColor != was[3], hex(b.FillColor))
    undone('Colors', 'Format AutoShape', was, look)


def rest():
    """connectors, text turned by 90 degrees, Default for new objects, a table's borders, a scheme added and deleted"""
    s, t, o = slide()
    k = add(s, 'ConnectorShape', 2540, 9000, 5000, 3000)
    ctrl.select(k)
    was = k.EdgeKind.value
    run('.uno:FormatLine')
    press('alt+n', 'c')
    close()
    check('Connector: curved', k.EdgeKind.value == 'CURVE', (was, k.EdgeKind.value))
    um.undo()
    check('Connector: Undo', k.EdgeKind.value == was, k.EdgeKind.value)
    std = doc.StyleFamilies.getByName('graphics').getByName('standard')
    for kind in ('CustomShape', 'TextShape'):
        b = add(s, kind, 2540, 9000, 5080, 2540)
        if kind == 'CustomShape':                          # what the Drawing toolbar makes
            b.CustomShapeEngine = 'com.sun.star.drawing.EnhancedCustomShapeEngine'
            g = PropertyValue(); g.Name, g.Value = 'Type', 'rectangle'; b.CustomShapeGeometry = (g,)
        else:
            b.LineStyle = uno.Enum('com.sun.star.drawing.LineStyle', 'SOLID')
        b.String = 'some text'
        um.clear()
        ctrl.select(b)
        look = lambda: (std.LineWidth, b.WritingMode, b.TextWritingMode.value, b.Size.Width, b.Size.Height)
        was = look()
        run('.uno:FormatArea')
        press('alt+w'); write('2.25'); press('alt+f', 'ctrl+Tab', 'ctrl+Tab', 'ctrl+Tab', 'alt+e')
        close()
        check(kind + ': text turned by 90 degrees', b.WritingMode == 5 if kind == 'CustomShape' else b.TextWritingMode.value == 'TB_RL', look())
        check(kind + ': Default for new objects', round(std.LineWidth / 35.28, 1) in (2.2, 2.3), std.LineWidth)
        undone(kind, 'Format AutoShape' if kind == 'CustomShape' else 'Format Text Box', was, look)
    g = add(s, 'TableShape', 2540, 9000, 12000, 4000)
    g.Model.Columns.insertByIndex(0, 1); g.Model.Rows.insertByIndex(0, 1)
    um.clear()
    ctrl.select(g)
    c, e = g.Model.getCellByPosition(0, 0), g.Model.getCellByPosition(1, 1)
    look = lambda: (c.TopBorder.OuterLineWidth, c.BottomBorder.OuterLineWidth, e.BottomBorder.OuterLineWidth, e.TopBorder.OuterLineWidth)
    was = look()
    run('.uno:FormatArea')
    press('alt+s', 'Home', 'Down', 'Tab', 'Tab', 'Tab', 'space')
    close()
    check('Borders: the button for the upper side', look()[0] != was[0] and look()[1:] == was[1:], (was, look()))
    um.undo()
    check('Borders: Undo', look() == was, look())
    p = __import__('os').path.expanduser('~/.config/paneless/ppt-schemes.json')
    had = open(p).read() if __import__('os').path.exists(p) else None
    schemes = lambda: len(__import__('json').load(open(p))) if __import__('os').path.exists(p) else 0
    try:
        ctrl.select(None)
        run('.uno:ThemeDialog')
        press('Right', 'Right', 'alt+l'); time.sleep(0.5)
        n = schemes()
        check('Color Scheme: Delete Scheme', n > 0, n)
        press('ctrl+Tab', 'alt+s', 'Right', 'alt+o'); time.sleep(1)
        press('alt+c', 'Home', 'Return'); time.sleep(0.6)
        press('alt+d'); time.sleep(0.5)
        check('Color Scheme: Add As Standard Scheme', schemes() == n + 1, (n, schemes()))
        close('Escape')
    finally:
        if had is None:
            __import__('os').path.exists(p) and __import__('os').remove(p)
        else:
            open(p, 'w').write(had)


for step in sys.argv[1:] or STEPS:
    try:
        globals()[step]()
    except Exception as e:
        import traceback
        traceback.print_exc()
        check(step, False, e)
print('%d wrong' % bad)
sys.exit(bool(bad))
