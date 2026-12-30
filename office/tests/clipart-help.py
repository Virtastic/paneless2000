#!/usr/bin/python3
"""Insert ClipArt in Word, Excel and an opened chart, LibreOffice's sidebar that stays away, and Office's Help windows, worked by the keyboard (XTEST) and asked
from the document.  In a throw-away machine, as the user, one program at a time, new and with nothing else on the screen:
  paneless-office winword --writer --norestore --accept='pipe,name=probe;urp'        (excel --calc, powerpnt --impress)
  clipart-help.py [STEP ...]       one line for each check; exit code 1 if one failed; about a minute for each program
Steps: Word: clips closed map_ help fields equation    Excel: clips closed chart help    PowerPoint: closed newslide help
"""
import ctypes
import os
import re
import subprocess
import sys
import threading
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


APPS = {'com.sun.star.text.TextDocument': 'word', 'com.sun.star.sheet.SpreadsheetDocument': 'excel', 'com.sun.star.presentation.PresentationDocument': 'powerpoint'}


def take_document():
    global frame, doc, ctrl, app
    fs = desk.Frames
    for f in (fs.getByIndex(i) for i in range(fs.Count)):
        m = f.getController() and f.getController().getModel()
        a = m and next((a for s, a in APPS.items() if m.supportsService(s)), None)
        if a:
            frame, ctrl, doc, app = f, f.getController(), m, a


def windows():
    """titles, the one on top last"""
    def ask(*a):
        return subprocess.run(('xprop',) + a, capture_output=True, text=True).stdout
    return [(w, (re.findall(r'"(.*)"', ask('-id', w, '_NET_WM_NAME')) or [''])[0]) for w in re.findall('0x[0-9a-f]+', ask('-root', '_NET_CLIENT_LIST_STACKING'))]


def active():
    w = re.findall('0x[0-9a-f]+', subprocess.run(('xprop', '-root', '_NET_ACTIVE_WINDOW'), capture_output=True, text=True).stdout)
    return dict((int(i, 16), t) for i, t in windows()).get(int(w[0], 16)) if w else None


def page():
    return doc.DrawPage if app == 'word' else ctrl.ActiveSheet.DrawPage if app == 'excel' else ctrl.CurrentPage


def enabled(f, cmd):
    """as a menu asks for it"""
    class L(unohelper.Base, XStatusListener):
        on = None
        def statusChanged(self, e): self.on = e.IsEnabled
        def disposing(self, e): pass
    url = uno.createUnoStruct('com.sun.star.util.URL')
    url.Complete = cmd
    url = new('com.sun.star.util.URLTransformer').parseStrict(url)[1]
    d = f.queryDispatch(url, '', 0)
    if d is None:
        return None
    x = L()
    d.addStatusListener(x, url)
    time.sleep(.3)
    d.removeStatusListener(x, url)
    return x.on


def sidebar(c=None):
    b = (c or ctrl).getSidebar()
    return b is not None and b.isVisible()


def clips():
    if app == 'word':
        doc.Text.setString('one two three')
        v = ctrl.ViewCursor
        v.gotoStart(False)
        v.goRight(4, False)
    else:
        ctrl.select(ctrl.ActiveSheet.getCellRangeByName('C5'))
    doc.UndoManager.clear()
    n = page().Count
    run('.uno:Gallery', 'Tab', 'Tab', 'Tab', 'alt+o', wait=2.5)          # the first category, then its second clip
    check('the box is Insert ClipArt', active() == 'Insert ClipArt', active())
    check('no sidebar', not sidebar())
    press('Right', 'alt+n')
    time.sleep(1.5)
    press('Escape')
    s = page().getByIndex(page().Count - 1) if page().Count else None
    check('Insert ClipArt: one drawing more', page().Count == n + 1 and s.ShapeType.endswith(('GraphicObjectShape', 'FrameShape')) and s.Size.Width > 500, (page().Count, s and s.ShapeType))
    if app == 'word' and s:
        c = doc.Text.createTextCursorByRange(s.Anchor.Start)
        c.gotoStart(True)
        check('it stands at the insertion point', c.String == 'one ' and doc.GraphicObjects.getByIndex(0).AnchorType.value == 'AS_CHARACTER', c.String)
    elif s:
        a = ctrl.ActiveSheet.getCellRangeByName('C5').Position
        check('it stands at the chosen cell', abs(s.Position.X - a.X) < 60 and abs(s.Position.Y - a.Y) < 60, (s.Position.X, a.X, s.Position.Y, a.Y))
    t = doc.UndoManager.getAllUndoActionTitles()
    check('one step in the Undo list', t == ('Insert Clip Art',), t)
    doc.UndoManager.undo()
    check('Undo takes it away', page().Count == n, page().Count)
    doc.UndoManager.redo()
    check('Redo brings it back', page().Count == n + 1, page().Count)
    doc.UndoManager.undo()
    doc.UndoManager.clear()
    run('.uno:Gallery', wait=2.5)
    write('star')
    press('Return', 'alt+n')
    time.sleep(1.5)
    press('Escape')
    check('a clip that was searched for', page().Count == n + 1, page().Count)
    doc.UndoManager.undo()
    doc.UndoManager.clear()
    run('.uno:Gallery', 'Escape', wait=2.5)
    check('Close changes nothing', page().Count == n and not doc.UndoManager.isUndoPossible(), page().Count)
    check('the command can be used', enabled(frame, '.uno:Gallery') is True)
    if app == 'word':
        s = doc.createInstance('com.sun.star.text.TextSection')
        s.IsProtected = True
        c = doc.Text.createTextCursor()
        c.gotoEnd(True)
        doc.Text.insertTextContent(c, s, True)
        ctrl.ViewCursor.gotoStart(False)
        ctrl.ViewCursor.goRight(4, False)
    else:
        ctrl.ActiveSheet.protect('')
    time.sleep(1)
    check('greyed where the document is protected', enabled(frame, '.uno:Gallery') is False)
    run('.uno:Gallery', wait=2)
    check('and nothing opens', active() != 'Insert ClipArt', active())
    if app == 'word':
        s.IsProtected = False
        s.dispose()
    else:
        ctrl.ActiveSheet.unprotect('')


def closed():
    """no way opens the sidebar: commands, LibreOffice's keys, double clicks go the same way"""
    for c in ('.uno:Sidebar', '.uno:SidebarDeck.PropertyDeck', '.uno:SidebarDeck.GalleryDeck', '.uno:SidebarDeck.NavigatorDeck', '.uno:SidebarDeck.StyleListDeck', '.uno:SidebarShow') + \
            (('.uno:Navigator',) if app == 'excel' else ()):
        run(c, wait=.6)
        check('no sidebar from ' + c, not sidebar())
    for k in ['alt+%d' % i for i in range(1, 10)] + ['ctrl+F5']:
        press(k)
        press('Escape')
    check('no sidebar from Alt+1 to Alt+9 and Ctrl+F5', not sidebar())
    press('Escape')
    b = ctrl.getSidebar()
    check('its command is greyed', enabled(frame, '.uno:Sidebar') is False)


def help_window(what, *names):
    t = [x for _w, x in windows()]
    n = 'Microsoft %s Help' % {'word': 'Word', 'excel': 'Excel', 'powerpoint': 'PowerPoint'}[app]
    check('%s: %s is in front' % (what, n), active() == n, (active(), t))
    check('%s: no other help, no browser' % what, not [x for x in t if 'LibreOffice' in x or 'Internet Explorer' in x], t)
    left = [x for x in os.listdir(os.path.expanduser('~/My Documents')) if x.endswith('.tmp')]
    check('%s: nothing is left in My Documents' % what, not left, left)
    press('alt+F4')
    time.sleep(1)


def help():
    press('F1')
    time.sleep(4)
    help_window('F1')
    run('.uno:HelpIndex', wait=4)
    help_window('Help menu')


def fields():
    """a window that is still LibreOffice's"""
    run('.uno:InsertField', 'F1', wait=2.5)
    time.sleep(4)
    help_window('F1 in Field')
    run('.uno:InsertField')                                 # it is open: this closes it


def equation():
    run('.uno:InsertObjectStarMath', wait=3)
    c = desk.getCurrentFrame().getController()
    check('an equation is open', c.getModel().supportsService('com.sun.star.formula.FormulaProperties'))
    check('without the sidebar', not sidebar(c))
    press('F1')
    time.sleep(4)
    help_window('F1 in an equation')
    press('Escape', 'Escape')
    run('.uno:Undo')


def chart():
    global frame
    from com.sun.star.awt import Rectangle
    sh = ctrl.ActiveSheet
    for i in range(4):
        sh.getCellByPosition(0, i).Value = i + 1
    if not sh.Charts.hasByName('c1'):
        sh.Charts.addNewByName('c1', Rectangle(5000, 2000, 12000, 8000), (sh.getCellRangeByName('A1:A4').RangeAddress,), False, False)
    ctrl.select(sh.DrawPage.getByIndex(sh.DrawPage.Count - 1))
    new('com.sun.star.frame.DispatchHelper').executeDispatch(frame, '.uno:ObjectMenue', '', 0, arg(VerbID=uno.Any('short', 0)))
    time.sleep(2)
    m = sh.Charts.getByName('c1').EmbeddedObject
    f, dp = m.CurrentController.Frame, m.DrawPage
    n = dp.Count
    check('chart: the command can be used', enabled(f, '.uno:Gallery') is True, enabled(f, '.uno:Gallery'))
    keep, frame = frame, f
    run('.uno:Gallery', 'Tab', 'Tab', 'Tab', 'alt+o', wait=2.5)
    check('chart: the box is Insert ClipArt', active() == 'Insert ClipArt', active())
    press('alt+n')
    time.sleep(1.5)
    press('Escape')
    s = dp.getByIndex(dp.Count - 1)
    check('chart: one picture more', dp.Count == n + 1 and s.ShapeType.endswith('GraphicObjectShape') and 100 < s.Size.Width <= 6000, (dp.Count, s.ShapeType, s.Size.Width))
    um = m.UndoManager
    check('chart: one step in the Undo list', um.getAllUndoActionTitles() == ('Insert Clip Art',), um.getAllUndoActionTitles())
    press('ctrl+z')
    time.sleep(1)
    check('chart: Undo', dp.Count == n, dp.Count)
    press('ctrl+y')
    time.sleep(1)
    check('chart: Redo', dp.Count == n + 1 and um.getAllUndoActionTitles() == ('Insert Clip Art',), (dp.Count, um.getAllUndoActionTitles()))
    press('F1')
    time.sleep(4)
    frame = keep
    help_window('F1 in a chart')
    check('chart: no sidebar', not sidebar())
    press('Escape', 'Escape')


def map_():
    """View > Document Map: a pane at the left, no window of its own"""
    was = len(windows())
    run('.uno:Navigator', wait=1.5)
    c = new('com.sun.star.configuration.ConfigurationProvider').createInstanceWithArguments('com.sun.star.configuration.ConfigurationAccess',
                                                                                          arg(nodepath='/org.openoffice.Office.Views/Windows'))
    d = c.getByName('swriter/10366').UserData.getByName('Data')
    check('Document Map: no window of its own', len(windows()) == was, windows())
    check('Document Map: it stands at the left', 'AL:(4,' in d, d)
    run('.uno:Navigator')


def newslide():
    """the button on the toolbar has no arrow"""
    c = new('com.sun.star.configuration.ConfigurationProvider').createInstanceWithArguments('com.sun.star.configuration.ConfigurationAccess',
                                                                                          arg(nodepath='/org.openoffice.Office.UI.Controller/Registered/ToolBar'))
    check('New Slide is a plain button', not c.hasByName('InsertPage'))


STEPS = {'word': ['clips', 'closed', 'map_', 'help', 'fields', 'equation'], 'excel': ['clips', 'closed', 'chart', 'help'], 'powerpoint': ['closed', 'newslide', 'help']}
begun = time.time()
take_document()
for step in sys.argv[1:] or STEPS[app]:
    try:
        globals()[step]()
    except Exception as e:
        check('%s goes to its end' % step, False, '%s %s' % (type(e).__name__, e))
new_ones = [n for n in os.listdir('/var/crash') if os.path.getmtime('/var/crash/' + n) > begun] if os.path.isdir('/var/crash') else []
check('no window left a crash report', not new_ones, new_ones)
sys.exit(bool(bad))
