#!/usr/bin/python3
"""PowerPoint's boxes of the menus File, Edit, View, Insert and Slide Show, and a running show, worked by the keyboard (XTEST), every result asked from the
presentation.  In a throw-away machine, as the user, with a new PowerPoint and nothing else on the screen:
  paneless-office powerpnt --impress --norestore --accept='pipe,name=probe;urp'
  ppt-show.py [STEP ...]       one line for each check; exit code 1 if one failed
Steps: cancel transition animation preset action shows setup header page date table find newslide insert clips print file sorter show more     (file: saves as .ppt and opens it again)
"""
import ctypes
import os
import sys
import threading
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
desk = new('com.sun.star.frame.Desktop')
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
        key({' ': 'space', '-': 'minus', '.': 'period', '/': 'slash'}.get(c, c))
        if c.isupper():
            key('Shift_L', 0)
    time.sleep(0.3)


def check(what, good, more=''):
    global bad
    bad += not good
    print('%-4s %s%s' % ('ok' if good else 'FAIL', what, '' if good else '   ' + repr(more)), flush=True)



def arg(**k):
    out = []
    for n, v in k.items():
        p = PropertyValue()
        p.Name, p.Value = n, v
        out.append(p)
    return tuple(out)


def run(cmd, *keys, wait=1.2):
    url = uno.createUnoStruct('com.sun.star.util.URL')
    url.Complete = cmd
    url = new('com.sun.star.util.URLTransformer').parseStrict(url)[1]
    d = frame.queryDispatch(url, '', 0)                         # as a menu does it; the DispatchHelper would wait until a file window is closed again
    threading.Thread(target=d.dispatch, args=(url, ()), daemon=True).start()
    time.sleep(wait)
    press(*keys)
    if keys:
        time.sleep(0.4)


def take_document():
    global frame, doc, ctrl
    fs = desk.Frames
    for f in (fs.getByIndex(i) for i in range(fs.Count)):
        if f.getController() and f.getController().getModel() and f.getController().getModel().supportsService('com.sun.star.presentation.PresentationDocument'):
            frame, ctrl, doc = f, f.getController(), f.getController().getModel()


def slide(n):
    return doc.DrawPages.getByIndex(n)


def deck():
    """five slides: a title slide, bulleted lists, on the second one a box beside the text"""
    pres, c = doc.Presentation, doc.getCustomPresentations()    # what an earlier step left; never CustomShow = '' (LibreOffice dies at the next save)
    pres.IsShowAll = False
    pres.IsShowAll = True
    for n in c.ElementNames:
        c.removeByName(n)
    pres.IsEndless = pres.IsAutomatic = False
    while doc.DrawPages.Count > 1:
        doc.DrawPages.remove(slide(1))
    p = slide(0)
    p.TransitionType = p.TransitionSubtype = p.Change = 0
    p.HighResDuration, p.LoopSound, p.Visible = 1.0, False, True
    n = p.NotesPage
    for i in range(n.Count):
        if 'NotesShape' in n.getByIndex(i).ShapeType:
            n.getByIndex(i).String = ''
    p.Layout = 0
    p.getByIndex(0).String, p.getByIndex(1).String = 'Training', 'Learning to work'
    for i, (t, lines) in enumerate((('Introduction', ((0, 'Define the subject'), (1, 'State what is learned'), (0, 'Find background'), (0, 'Interest'))), ('Agenda', ((0, 'List the topics'), (0, 'List the times'))),
                                    ('Overview', ((0, 'The big picture'),)), ('Vocabulary', ((0, 'Glossary of terms'),)))):
        p = doc.DrawPages.insertNewByIndex(i)
        p.Layout = 1
        p.getByIndex(0).String = t
        s = p.getByIndex(1)
        s.String = '\n'.join(x for _l, x in lines)
        e = s.createEnumeration()
        for level, _x in lines:
            e.nextElement().NumberingLevel = level
    p = slide(1)
    s = doc.createInstance('com.sun.star.drawing.CustomShape')
    p.add(s)
    z, q = s.Size, s.Position
    z.Width, z.Height, q.X, q.Y = 5000, 3000, 18000, 13000
    s.setSize(z); s.setPosition(q)
    s.FillColor, s.String = 0x3366ff, 'Box'
    ctrl.setCurrentPage(p)
    doc.UndoManager.clear()
    doc.setModified(False)


def undone(what, before, read):
    n = len(doc.UndoManager.getAllUndoActionTitles())
    doc.UndoManager.undo()
    check(what + ': one Undo takes it back', read() == before and n - len(doc.UndoManager.getAllUndoActionTitles()) == 1, (n, read(), before))
    doc.UndoManager.redo()


def trans(p):
    return p.TransitionType, p.TransitionSubtype, bool(p.TransitionDirection), round(p.TransitionDuration, 2), p.Change, round(p.HighResDuration), p.Sound, p.LoopSound


def transition():
    was = trans(slide(1))
    run('.uno:SlideChangeWindow', 'Down', 'Down', 'alt+m', 'alt+c', 'alt+a')      # Blinds Vertical is the third line
    now = trans(slide(1))
    check('Slide Transition: effect, speed and time stand in the slide', now[0] == uno.getConstantByName('com.sun.star.animations.TransitionType.BLINDSWIPE') and now[3] == .75 and now[4] == 1 and now[5] == 0, now)
    check('Slide Transition: Apply changes one slide only', trans(slide(2)) == was, trans(slide(2)))
    undone('Slide Transition', was, lambda: trans(slide(1)))


def fx(p):
    sys.path.insert(0, '/usr/lib/libreoffice/share/extensions/paneless-office/pythonpath')
    import paneless_ppt
    return [(s.String[:6], {k: x for k, x in v.items()}) for s, v in paneless_ppt.read_effects(p)]


def animation():
    ctrl.select(slide(1).getByIndex(0))
    was = fx(slide(1))
    run('.uno:CustomAnimation', 'space', 'Down', 'space', 'Return', wait=1.6)
    now = fx(slide(1))
    check('Custom Animation: two objects ticked, Fly From Left', len(now) == 2 and all(v['effect'] == 'fly' and v['way'] == 'left' for _s, v in now), now)
    undone('Custom Animation', was, lambda: fx(slide(1)))




def preset():
    ctrl.select(slide(1).getByIndex(0))
    run('paneless.office:Show?Preset=Dissolve', wait=1)
    now = fx(slide(1))
    check('Preset Animation: Dissolve on the title', len(now) == 1 and now[0][1]['effect'] == 'dissolve', now)
    run('paneless.office:Show?Preset=Off', wait=1)
    check('Preset Animation: Off takes it away', fx(slide(1)) == [], fx(slide(1)))


def act():
    s = slide(1).getByIndex(2)
    return s.OnClick.value, s.Bookmark


def action():
    ctrl.select(slide(1).getByIndex(2))
    was = act()
    run('.uno:AnimationEffects', 'alt+h', 'Tab', 'l', 'Return')              # Last Slide
    check('Action Settings: hyperlink to the last slide', act()[0] == 'LASTPAGE', act())
    undone('Action Settings', was, act)
    run('.uno:AnimationEffects', 'alt+n', 'alt+p', 'Tab', 'a', 'Return')     # Applause
    check('Action Settings: a sound on a click', act()[0] == 'SOUND' and 'applause' in act()[1], act())
    run('.uno:AnimationEffects', 'alt+r', 'Tab')
    write('gedit')
    press('Escape')
    check('Action Settings: Esc changes nothing', act()[0] == 'SOUND', act())


def shows():
    c = doc.CustomPresentations
    read = lambda: [(n, [c.getByName(n).getByIndex(i).Name for i in range(c.getByName(n).Count)]) for n in c.ElementNames]
    was = read()
    run('.uno:CustomShowDialog', 'alt+n', 'alt+p', 'Down', 'alt+a', 'Down', 'Down', 'alt+a', 'alt+n')
    write('Short')
    press('Return', 'Escape')
    time.sleep(0.6)
    check('Custom Shows: a new show with two slides', read() == [('Short', [slide(1).Name, slide(3).Name])], read())
    undone('Custom Shows', was, read)


def setup():
    p = doc.Presentation
    read = lambda: (p.IsFullScreen, p.IsEndless, p.IsShowAll, p.CustomShow, p.AllowAnimations, p.IsAutomatic)
    was = read()
    run('.uno:PresentationDialog', 'alt+l', 'alt+t', 'alt+m', 'alt+f', 'Tab')
    write('2')
    press('Tab', '4', 'Return')
    now = read()
    check('Set Up Show: loop, without animation, by hand, slides 2 to 4', now == (True, True, False, 'Slides 2 to 4', False, True), now)
    undone('Set Up Show', was, read)
    p.IsShowAll = False                                         # lets go of the custom show; never p.CustomShow = '': LibreOffice dies of it at the next save
    p.IsShowAll, p.IsEndless, p.AllowAnimations, p.IsAutomatic = True, False, True, False
    c = doc.CustomPresentations
    # a chosen show is removed in the box, then everything is saved
    c.insertByName('Last', c.createInstance())
    c.getByName('Last').insertByIndex(0, slide(1))
    p.CustomShow = 'Last'
    n = len([x for x in c.ElementNames if not x.startswith('Slides ')])
    run('.uno:CustomShowDialog', *(['Down'] * (n - 1) + ['alt+r', 'Escape']))
    time.sleep(.8)
    doc.storeToURL('file:///tmp/ppt-show-test.odp', arg(FilterName='impress8'))
    os.remove('/tmp/ppt-show-test.odp')
    check('Custom Shows: the chosen show removed, then saved', 'Last' not in c.ElementNames and p.CustomShow == '' and p.IsShowAll, (c.ElementNames, p.CustomShow, p.IsShowAll))


def header():
    read = lambda: [(p.IsDateTimeVisible, p.IsDateTimeFixed, p.IsPageNumberVisible, p.IsFooterVisible, p.FooterText) for p in (slide(i) for i in range(5))]
    for i in range(5):
        p = slide(i)
        p.IsDateTimeVisible = p.IsPageNumberVisible = p.IsFooterVisible = False
    was = read()
    run('.uno:HeaderAndFooter', 'alt+d', 'alt+n', 'alt+f', 'Tab')
    write('Foot')
    press('alt+s', 'alt+y')
    now = read()
    check('Header and Footer: on all slides but the title slide', now[0][0] is False and now[0][3] is False and all(x[0] and x[2] and x[3] and x[4] == 'Foot' for x in now[1:]), now)
    undone('Header and Footer', was, read)


def page():
    read = lambda: (slide(1).Width, slide(1).Height, slide(1).NotesPage.Width > slide(1).NotesPage.Height)
    box = lambda: (slide(1).getByIndex(2).Position.X, slide(1).getByIndex(2).Size.Width)
    was, old = read(), box()
    run('paneless.office:Show?PageSetup', 'Down', 'Down', 'Down', 'alt+a', 'Return', wait=1.5)       # 35mm Slides
    time.sleep(1)
    check('Page Setup: 35mm Slides, notes sideways', read() == (28575, 19050, True), read())
    check('Page Setup: the objects go with the page', abs(box()[0] - old[0] * 1.125) < 60, (box(), old))
    undone('Page Setup', was, read)
    doc.UndoManager.undo()
    check('Page Setup: Undo puts the objects back', max(abs(a - b) for a, b in zip(box(), old)) < 3, (box(), old))


def date():
    s = slide(1).getByIndex(2)
    ctrl.select(s)
    run('.uno:InsertDateFieldVar', 'Down', 'Down', 'Return')
    check('Date and Time: written into the chosen object', s.String == 'Box' + time.strftime('%-d %B %Y'), s.String)
    undone('Date and Time', 'Box', lambda: s.String)
    s.String = 'Box'
    run('.uno:InsertDateFieldVar', 'alt+u', 'Down', 'Return')
    e = s.createEnumeration().nextElement().createEnumeration()
    parts = []
    while e.hasMoreElements():
        parts.append(e.nextElement().String)
    check('Date and Time: Update automatically is a field', s.String == 'Box' + time.strftime('%m/%d/%y') and parts == ['Box', ''], (s.String, parts))


def table():
    n = slide(1).Count
    run('.uno:InsertTable', '3', 'Tab', '4', 'Return')
    time.sleep(0.5)
    s = slide(1).getByIndex(slide(1).Count - 1)
    check('Insert Table: 3 columns, 4 rows', slide(1).Count == n + 1 and (s.Model.ColumnCount, s.Model.RowCount) == (3, 4), slide(1).Count)
    ctrl.select(slide(1).getByIndex(0))


def find():
    run('.uno:SearchDialog')
    write('glossary')
    press('Return')
    check('Find: goes to the slide with the word', ctrl.CurrentPage.Number == 5, ctrl.CurrentPage.Number)
    press('Escape')
    time.sleep(0.4)
    ctrl.setCurrentPage(slide(1))
    run('slot:5961', 'alt+n')
    write('list')
    press('alt+p')
    write('Rows')
    press('alt+a')
    time.sleep(0.8)
    check('Replace All: both places', slide(2).getByIndex(1).String == 'Rows the topics\nRows the times', slide(2).getByIndex(1).String)
    press('Return', 'Escape')
    time.sleep(0.4)
    undone('Replace All', 'List the topics\nList the times', lambda: slide(2).getByIndex(1).String)


def state():
    return [trans(slide(i)) for i in range(5)], fx(slide(1)), [s.String for s in (slide(1).getByIndex(i) for i in range(slide(1).Count))], act(), doc.UndoManager.getAllUndoActionTitles(), doc.isModified(), slide(0).Width, doc.CustomPresentations.ElementNames


def cancel():
    for name, cmd, keys in (('Slide Transition', '.uno:SlideChangeWindow', ['Down', 'alt+s', 'alt+c']), ('Custom Animation', '.uno:CustomAnimation', ['space']), ('Action Settings', '.uno:AnimationEffects', ['alt+h']),
                            ('Set Up Show', '.uno:PresentationDialog', ['alt+l', 'alt+m']), ('Header and Footer', '.uno:HeaderAndFooter', ['alt+d', 'alt+n']), ('Page Setup', 'paneless.office:Show?PageSetup', ['b']),
                            ('Date and Time', '.uno:InsertDateFieldVar', ['Down']), ('Insert Table', '.uno:InsertTable', ['5']), ('Print', '.uno:Print', ['3', 'alt+g'])):
        ctrl.select(slide(1).getByIndex(2))
        was = state()
        run(cmd, *keys, 'Escape')
        check('%s: Esc changes nothing' % name, state() == was, (state(), was))


def sorter():
    """the Slide Sorter: what is marked there"""
    run('.uno:DiaMode', wait=1)
    c = frame.getController()
    uno.invoke(c, 'select', (uno.Any('[]com.sun.star.drawing.XDrawPage', (slide(1), slide(2))),))
    time.sleep(.3)
    read = lambda: [trans(slide(i)) for i in range(5)]
    was = read()
    run('.uno:SlideChangeWindow', 'Down', 'Down', 'alt+s', 'alt+a')
    now = read()
    check('Slide Sorter: Slide Transition for both marked slides', now[1] == now[2] != was[1] and now[0] == was[0] and now[3:] == was[3:], now)
    undone('Slide Sorter: Slide Transition', was, read)
    run('paneless.office:Show?Preset=Dissolve', wait=.6)
    check('Slide Sorter: Preset Animation for the text of both', all(fx(slide(i)) for i in (1, 2)) and not fx(slide(3)), [fx(slide(i)) for i in range(5)])
    undone('Slide Sorter: Preset Animation', [[], []], lambda: [fx(slide(i)) for i in (1, 2)])
    begin_ = '.uno:PresentationCurrentSlide'
    run(begin_, wait=2)
    check('Slide Sorter: the show begins with the marked slide', doc.Presentation.isRunning() and doc.Presentation.getController().getCurrentSlide().Number == 2)
    press('Escape')
    time.sleep(.5)
    run('.uno:NormalMultiPaneGUI', wait=1)
    take_document()


def titles():
    return [slide(i).getByIndex(0).String for i in range(doc.DrawPages.Count)]


def newslide():
    """New Slide by Ctrl+M, menu and button; its box can be switched off (Tools > Options > View > New slide dialog)"""
    import configparser
    ini = os.path.expanduser('~/.config/paneless/powerpoint.ini')
    had = open(ini).read() if os.path.exists(ini) else None

    def asks():
        c = configparser.ConfigParser()
        c.read(ini)
        return c.get('startup', 'show_new_slide_dialog', fallback='yes') != 'no'
    count = lambda: doc.DrawPages.Count
    try:
        if not asks():
            os.remove(ini)
        ctrl.setCurrentPage(slide(1))
        n, was = count(), titles()
        press('ctrl+m')
        time.sleep(1.4)
        press('Escape')
        check('New Slide: Cancel', count() == n)
        press('ctrl+m')
        time.sleep(1.4)
        press('Right', 'Return')
        time.sleep(.8)
        check('New Slide by Ctrl+M: 2 Column Text behind the second slide', count() == n + 1 and slide(2).Layout == 3 and titles()[:2] == was[:2], (count(), slide(2).Layout))
        undone('New Slide', n, count)
        doc.UndoManager.undo()
        ctrl.setCurrentPage(slide(1))
        run('.uno:InsertSlide', wait=1.4)                       # the button's command
        press('alt+d', 'Return')
        time.sleep(.8)
        check("New Slide: Don't show this dialog box again", count() == n + 1 and slide(2).Layout == 1 and not asks(), (count(), asks()))
        doc.UndoManager.undo()
        ctrl.setCurrentPage(slide(1))
        press('ctrl+m')
        time.sleep(1)
        check('New Slide without the box: a Bulleted List at once', count() == n + 1 and slide(2).Layout == 1, count())
        doc.UndoManager.undo()
    finally:
        if had is None:
            if os.path.exists(ini):
                os.remove(ini)
        else:
            with open(ini, 'w') as f:
                f.write(had)


def insert():
    """Insert menu, Hide Slide, Send To Microsoft Word"""
    home = os.path.expanduser('~')
    deck_, lines, sound = (os.path.join(home, n) for n in ('finder.odp', 'outline.txt', 'sound.wav'))
    try:
        doc.storeToURL(uno.systemPathToFileUrl(deck_), arg(FilterName='impress8'))
        ctrl.setCurrentPage(slide(1))
        was = titles()
        run('paneless.office:Show?Finder', wait=1.4)
        write('finder.odp')
        press('Return')
        time.sleep(2.5)
        press('Right', 'Right', 'shift+Right', 'alt+i')
        time.sleep(1.5)
        press('Escape')
        check('Slide Finder: slides 3 and 4 come behind the second', titles() == was[:2] + was[2:4] + was[2:], titles())
        undone('Slide Finder', was, titles)
        doc.UndoManager.undo()
        with open(lines, 'w') as f:
            f.write('First\n\tone\n\t\tdeeper\nSecond\n\ttwo\n')
        ctrl.setCurrentPage(slide(1))
        run('paneless.office:Show?Outline', wait=1.8)
        write(lines)
        press('Return')
        time.sleep(1.8)
        check('Slides from Outline: two slides with their text', titles() == was[:2] + ['First', 'Second'] + was[2:] and slide(2).getByIndex(1).String == 'one\ndeeper', titles())
        undone('Slides from Outline', was, titles)
        doc.UndoManager.undo()
        import shutil
        shutil.copyfile('/usr/lib/libreoffice/share/gallery/sounds/romans.wav', sound)
        ctrl.setCurrentPage(slide(1))
        for key_, click in (('alt+y', False), ('alt+n', True)):
            n = slide(1).Count
            run('paneless.office:Show?Sound', wait=1.8)
            write(sound)
            press('Return')
            time.sleep(1)
            press(key_)
            time.sleep(1)
            s = slide(1).getByIndex(slide(1).Count - 1)
            e = slide(1).AnimationNode.createEnumeration()
            kinds = []
            while e.hasMoreElements():
                kinds.append(next((x.Value for x in e.nextElement().UserData if x.Name == 'node-type'), None))
            check('Sound from File: %s' % ('waits for its click' if click else 'plays with the slide'), slide(1).Count == n + 1 and s.ShapeType.endswith('MediaShape') and (6 in kinds) == click, (slide(1).Count, kinds))
            undone('Sound from File', n, lambda: slide(1).Count)
            doc.UndoManager.undo()
        run('paneless.office:Show?Button=Next', wait=1.4)
        press('Return')
        s = slide(1).getByIndex(slide(1).Count - 1)
        check('Action Buttons: Next goes to the next slide', s.OnClick.value == 'NEXTPAGE' and {p.Name: p.Value for p in s.CustomShapeGeometry}.get('Type') == 'mso-spt193')
        doc.UndoManager.undo()
        run('.uno:HideSlide', wait=.4)
        check('Hide Slide', not slide(1).Visible)
        undone('Hide Slide', True, lambda: slide(1).Visible)
        doc.UndoManager.undo()
        fs = desk.Frames
        n = fs.Count
        run('paneless.office:Show?WriteUp', 'alt+n', 'Return', wait=1.4)
        time.sleep(3)
        new_ = [fs.getByIndex(i) for i in range(fs.Count) if fs.getByIndex(i).getController().getModel().supportsService('com.sun.star.text.TextDocument')]
        t = new_[-1].getController().getModel() if new_ else None
        good = t is not None and t.TextTables.Count == 1 and t.TextTables.getByIndex(0).Rows.Count == 5 and t.GraphicObjects.Count == 5
        check('Send To Microsoft Word: a table with five slides', good, fs.Count - n)
        if t is not None:
            t.setModified(False)
            t.close(True)
        time.sleep(.5)
    finally:
        for f in (deck_, lines, sound):
            if os.path.exists(f):
                os.remove(f)


def pages_of(pdf):
    import subprocess
    out = []
    n = int(next(l.split()[1] for l in subprocess.run(['pdfinfo', pdf], capture_output=True, text=True).stdout.splitlines() if l.startswith('Pages:')))
    for i in range(1, n + 1):
        out.append(' '.join(subprocess.run(['pdftotext', '-f', str(i), '-l', str(i), pdf, '-'], capture_output=True, text=True).stdout.split()))
    return out


def print_():
    """Print's work without its window's file question: what would go to the printer"""
    import tempfile
    sys.path.insert(0, '/usr/lib/libreoffice/share/extensions/paneless-office/pythonpath')
    import paneless_pptprint
    from paneless_options import Settings
    s = Settings(ctx, frame, 'powerpoint')
    slide(3).Visible = False
    base = dict(what='s', per=6, order=True, grays=False, black=False, fit=False, frame=False, copies=1, collate=True, printer='')
    with tempfile.TemporaryDirectory() as d:
        def out(pages=None, **k):
            f = os.path.join(d, 'x.pdf')
            paneless_pptprint.out(s, dict(base, file=uno.systemPathToFileUrl(f), **k), pages)
            return pages_of(f)
        p = out([3, 2])
        check('Print: slides 3 and 2 in this order', [x.split()[0] for x in p] == ['Agenda', 'Introduction'], p)
        p = out(what='h', per=3, frame=True)
        check('Print: handouts, three on a page, without the hidden slide', len(p) == 2 and 'Overview' not in ' '.join(p) and 'Vocabulary' in p[1], p)
        p = out(what='h', hidden=True)
        check('Print: handouts, six on a page, with the hidden slide', len(p) == 1 and 'Overview' in p[0], p)
        p = out(what='n', black=True)
        check('Print: notes pages', len(p) == 4, p)
        p = out(what='o', grays=True)
        check('Print: the outline', len(p) == 1 and '1 Training' in p[0] and 'State what is learned' in p[0], p)
    check('Print: the presentation stays as it was', doc.DrawPages.Count == 5 and not slide(3).Visible)


def file():
    """saved as .ppt and opened again"""
    import tempfile
    from com.sun.star.presentation.ClickAction import NEXTPAGE
    p = slide(1)
    run('.uno:SlideChangeWindow', 'Down', 'Down', 'alt+m', 'alt+c', 'alt+a')
    ctrl.select(p.getByIndex(2))
    run('paneless.office:Show?Preset=Dissolve', wait=.6)
    p.getByIndex(2).OnClick = NEXTPAGE
    p.IsFooterVisible, p.FooterText = True, 'Foot'
    doc.Presentation.IsEndless = True
    c = doc.CustomPresentations
    x = c.createInstance()
    x.insertByIndex(0, slide(4)); x.insertByIndex(1, slide(1))
    c.insertByName('Short', x)
    was = trans(p), fx(p)
    with tempfile.TemporaryDirectory() as d:
        u = uno.systemPathToFileUrl(os.path.join(d, 'x.ppt'))
        doc.storeToURL(u, arg(FilterName='MS PowerPoint 97'))
        o = desk.loadComponentFromURL(u, '_blank', 0, arg(Hidden=True))
        try:
            q = o.DrawPages.getByIndex(1)
            check('.ppt: the transition', trans(q) == was[0], (trans(q), was[0]))
            check('.ppt: the animation', fx(q) == was[1], (fx(q), was[1]))
            check('.ppt: the action', any(getattr(q.getByIndex(i), 'OnClick', None) == NEXTPAGE for i in range(q.Count)))
            check('.ppt: the footer', q.IsFooterVisible and q.FooterText == 'Foot', q.FooterText)
            check('.ppt: Loop continuously', o.Presentation.IsEndless)
            k = o.CustomPresentations
            check('.ppt: the custom show', k.hasByName('Short') and [k.getByName('Short').getByIndex(i).Number for i in range(k.getByName('Short').Count)] == [5, 2], k.ElementNames)
        finally:
            o.close(True)
    c.removeByName('Short')
    doc.Presentation.IsEndless = False


def show():
    pres = doc.Presentation

    def at():
        c = pres.getController() if pres.isRunning() else None
        return c.getCurrentSlide().Number if c is not None and c.getCurrentSlide() is not None else 0

    def begin(cmd):
        run(cmd, wait=.3)
        for _ in range(50):
            time.sleep(.1)
            if at():
                break
        time.sleep(.6)
    slide(3).Visible = False
    begin('.uno:Presentation')
    c = pres.getController()
    check('Show: View Show begins with the first slide', at() == 1, at())
    seen = []
    for k in ('n', 'space', 'BackSpace', 'p', 'Return', 'Next', 'Prior', 'Right', 'Left', 'Down', 'Up'):
        press(k)
        time.sleep(.25)
        seen.append(at())
    check('Show: the keys for next and previous', seen == [2, 3, 2, 1, 2, 3, 2, 3, 2, 3, 2], seen)
    press('3', 'Return')
    check('Show: 3 and Enter', at() == 3, at())
    press('h')
    check('Show: H shows the hidden slide', at() == 4, at())
    press('n')
    check('Show: and goes on behind it', at() == 5, at())
    press('b')
    a = c.isPaused()
    press('b')
    check('Show: B makes the screen black and brings it back', a and not c.isPaused())
    press('ctrl+p')
    a = c.UsePen
    press('ctrl+a')
    check('Show: Ctrl+P pen, Ctrl+A arrow', a and not c.UsePen and c.MouseVisible)
    press('ctrl+h')
    time.sleep(.3)
    check('Show: Ctrl+H hides the pointer', not c.MouseVisible)
    press('shift+F10', 'g', 't', '2')
    time.sleep(.4)
    check('Show: menu, Go, By Title', at() == 2, at())
    press('shift+F10', 'g', 's')
    time.sleep(1.2)
    press('Home', 'Return')
    time.sleep(.6)
    check('Show: Slide Navigator', at() == 1, at())
    press('shift+F10', 't')
    time.sleep(1.2)
    write('Hello')
    press('alt+c')
    time.sleep(.4)
    n = slide(0).NotesPage
    n = [n.getByIndex(i).String for i in range(n.Count) if 'NotesShape' in n.getByIndex(i).ShapeType]
    check('Show: Speaker Notes', n == ['Hello'], n)
    press('5', 'Return', 'n')
    a = pres.isRunning()
    press('n')
    time.sleep(.5)
    check('Show: the black end, then PowerPoint again at the last slide', a and not pres.isRunning() and ctrl.CurrentPage.Number == 5, (a, ctrl.CurrentPage.Number))
    ctrl.setCurrentPage(slide(2))
    begin('.uno:PresentationCurrentSlide')
    check('Show: the button begins with the slide that is shown', at() == 3, at())
    press('minus')
    time.sleep(.4)
    check('Show: hyphen ends it', not pres.isRunning())
    before = [(slide(i).Change, slide(i).HighResDuration) for i in range(5)]
    begin('.uno:RehearseTimings')
    time.sleep(1.2)
    press('n', 'Escape')
    time.sleep(.8)
    press('alt+y')
    time.sleep(.5)
    now = [(slide(i).Change, slide(i).HighResDuration) for i in range(5)]
    check('Rehearse Timings: the times stand in the slides', now[0][0] == 1 and now[0][1] >= 2 and now[1][0] == 1 and now[2] == before[2], now)
    undone('Rehearse Timings', before, lambda: [(slide(i).Change, slide(i).HighResDuration) for i in range(5)])
    run('.uno:NormalMultiPaneGUI', wait=1)
    take_document()
    ctrl.setCurrentPage(slide(0))


def more():
    """what the other steps leave out"""
    # Slide Transition: Apply to All, a sound that loops
    run('.uno:SlideChangeWindow', 'Down', 'Down', 'alt+s', 'alt+u', 'a', 'alt+l', 'alt+t')
    now = [trans(slide(i)) for i in range(5)]
    check('Slide Transition: Apply to All, with a sound that loops', len(set(now)) == 1 and 'applause' in str(now[0][6]) and now[0][7] is True and now[0][3] > .75, now)
    # Action Settings: address, program, macro
    ctrl.select(slide(1).getByIndex(2))
    run('.uno:AnimationEffects', 'alt+h', 'Tab', 'u', wait=1.5)
    time.sleep(1.5)
    write('www.example.com')
    press('Return')
    time.sleep(.6)
    press('Return')
    time.sleep(.6)
    check('Action Settings: Hyperlink to URL', 'www.example.com' in act()[1], act())
    run('.uno:AnimationEffects', 'alt+r', 'Tab')
    write('notepad')
    press('Return')
    time.sleep(.8)
    check('Action Settings: Run program', act()[0] == 'PROGRAM' and 'notepad' in act()[1], act())
    # Custom Shows: Copy, Edit, Remove
    c = doc.CustomPresentations
    names = lambda: sorted(c.ElementNames)
    show_ = c.createInstance()
    show_.insertByIndex(0, slide(1))
    c.insertByName('Short', show_)
    run('.uno:CustomShowDialog', 'alt+y', 'Escape')
    time.sleep(.8)
    two = names()
    check('Custom Shows: Copy', len(two) == 2 and 'Short' in two, two)
    run('.uno:CustomShowDialog', 'Home', 'alt+r', 'Escape')
    time.sleep(.8)
    check('Custom Shows: Remove', len(names()) == 1, names())
    run('.uno:CustomShowDialog', 'Home', 'alt+e', 'alt+n')
    press('ctrl+a')
    write('Other')
    press('Return', 'Escape')
    time.sleep(.6)
    check('Custom Shows: Edit gives it another name', names() == ['Other'] and c.getByName('Other').Count == 1, names())
    c.removeByName(names()[0])
    # Header and Footer: Apply changes this slide only
    for i in range(5):
        slide(i).IsPageNumberVisible = False
    run('.uno:HeaderAndFooter', 'alt+n', 'alt+a')
    now = [slide(i).IsPageNumberVisible for i in range(5)]
    check('Header and Footer: Apply changes one slide only', now == [False, True, False, False, False], now)
    # Replace All: Match case alone, Find whole words only alone, neither (the box keeps its ticks)
    s = slide(1).getByIndex(2)
    for keys, want in ((('alt+c',), 'Cat dog condog'), (('alt+c', 'alt+y'), 'dog dog concat'), (('alt+y',), 'dog dog condog')):
        deck()                                              # new slides: the text of the last time is still being edited
        s = slide(1).getByIndex(2)
        s.String = 'Cat cat concat'
        ctrl.setCurrentPage(slide(1))
        ctrl.select(None)
        run('slot:5961', wait=1.2)
        press('alt+n', 'ctrl+a')
        write('cat')
        press('alt+p', 'ctrl+a')
        write('dog')
        press(*keys, 'alt+a')
        time.sleep(1)
        press('Return', 'Escape', 'Escape')
        time.sleep(.5)
        check('Replace All: ' + want, s.String == want, s.String)
    # the other keys of a show, and both mouse buttons
    pres = doc.Presentation
    run('.uno:Presentation', wait=2.5)
    k = pres.getController()
    press('w')
    a = k.isPaused()
    press('w')
    check('Show: W makes the screen white and brings it back', a and not k.isPaused())
    press('s')
    a = k.isPaused()
    press('s')
    check('Show: S stops and goes on', a and not k.isPaused())
    press('ctrl+a')
    a = k.MouseVisible
    press('a')
    b = k.MouseVisible
    press('a')
    check('Show: A hides and shows the arrow', a and not b and k.MouseVisible, (a, b, k.MouseVisible))
    press('ctrl+h', 'ctrl+u')
    T.XTestFakeMotionEvent.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_ulong]
    T.XTestFakeButtonEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
    for x in (600, 640, 680):
        T.XTestFakeMotionEvent(D, -1, x, 400, 0)
        X.XFlush(D)
        time.sleep(.2)
    a = k.MouseVisible
    time.sleep(4.5)
    check('Show: Ctrl+U shows the arrow when the mouse moves, then hides it', a and not k.MouseVisible, (a, k.MouseVisible))
    press('End')
    a = k.getCurrentSlide().Number
    for down in (1, 0):
        for n in (1, 3):
            T.XTestFakeButtonEvent(D, n, down, 0)
            X.XFlush(D)
        time.sleep(2.6 if down else .8)
    check('Show: both buttons for two seconds: the first slide', a == 5 and pres.isRunning() and k.getCurrentSlide().Number == 1, (a, pres.isRunning() and k.getCurrentSlide().Number))
    time.sleep(.8)
    for down in (1, 0):
        T.XTestFakeButtonEvent(D, 1, down, 0)
        X.XFlush(D)
        time.sleep(.3)
    time.sleep(.8)
    check('Show: the next click goes on', pres.isRunning() and k.getCurrentSlide().Number == 2, pres.isRunning() and k.getCurrentSlide().Number)
    press('Escape', 'Escape')
    if pres.isRunning():
        pres.end()
    time.sleep(1)


def clips():
    """Clip Art and the two Gallery commands; LibreOffice's sidebar stays away"""
    def seen():
        b = ctrl.getSidebar()
        return b is not None and b.isVisible()
    def last():
        return slide(1).getByIndex(slide(1).Count - 1)
    n = slide(1).Count
    run('.uno:Gallery', 'Tab', 'Tab', 'Tab', 'alt+o', wait=2.5)          # the first category, then its second clip
    press('Right', 'alt+n')
    time.sleep(1.5)
    press('Escape')
    check('Insert ClipArt: a drawing of the first category', slide(1).Count == n + 1 and last().ShapeType.endswith('GraphicObjectShape') and last().Size.Width > 500, (slide(1).Count, last().ShapeType))
    undone('Insert ClipArt', n, lambda: slide(1).Count)
    doc.UndoManager.undo()
    run('.uno:Gallery', wait=2.5)
    write('star')
    press('Return', 'alt+n')
    time.sleep(1.5)
    press('Escape')
    check('Insert ClipArt: a clip that was searched for', slide(1).Count == n + 1 and last().ShapeType.endswith('GraphicObjectShape'), slide(1).Count)
    doc.UndoManager.undo()
    run('.uno:Gallery', wait=2.5)
    press('Escape')
    check('Insert ClipArt: Close changes nothing', slide(1).Count == n and not doc.UndoManager.isUndoPossible(), slide(1).Count)
    run('paneless.office:Show?SoundClips', 'alt+o', 'alt+n', wait=2.5)
    time.sleep(1.5)
    press('alt+n')                                                      # play it at once? No
    time.sleep(1)
    press('Escape')
    check('Sound from Gallery', slide(1).Count == n + 1 and last().ShapeType.endswith('MediaShape'), (slide(1).Count, last().ShapeType))
    undone('Sound from Gallery', n, lambda: slide(1).Count)
    doc.UndoManager.undo()
    for c in ('.uno:Sidebar', '.uno:SidebarDeck.PropertyDeck', '.uno:SidebarDeck.GalleryDeck', '.uno:DesignerDialog', '.uno:ModifyPage', '.uno:MasterSlidesPanel'):
        run(c, wait=.6)
        check('no sidebar from ' + c, not seen())


STEPS = ['cancel', 'transition', 'animation', 'preset', 'action', 'shows', 'setup', 'header', 'page', 'date', 'table', 'find', 'newslide', 'insert', 'clips', 'print', 'file', 'sorter', 'show', 'more']
begun = time.time()
take_document()
for step in sys.argv[1:] or STEPS:
    deck()
    try:
        globals()['print_' if step == 'print' else step]()
    except Exception as e:
        check('%s goes to its end' % step, False, '%s %s' % (type(e).__name__, e))
new_ones = [n for n in os.listdir('/var/crash') if os.path.getmtime('/var/crash/' + n) > begun] if os.path.isdir('/var/crash') else []
check('no window left a crash report', not new_ones, new_ones)          # a mistake while a box opens is seen nowhere else
sys.exit(bool(bad))
