#!/usr/bin/python3
"""Tools > Customize with a real mouse and keyboard (XTEST), every result asked from Office itself.  In a throw-away machine, as the user, with
Office started like this and nothing else on the screen:
  paneless-office winword --writer --norestore --accept='pipe,name=probe;urp'      (excel --calc, powerpnt --impress)
  customize.py word|excel|powerpoint [STEP ...]          one line for each check; exit code 1 if one failed
Steps: ways lists toolbars commands menus openmenus free pictures modify mouse options keyboard keep resets leave    (keep: leaves an own toolbar; "kept" looks for it after a restart)
"""
import configparser
import ctypes
import os
import sys
import time

import gi
gi.require_version('Gdk', '3.0')
gi.require_version('Gtk', '3.0')
from gi.repository import Gdk, GLib, Gtk
import uno
from com.sun.star.awt import KeyEvent, Point
from com.sun.star.beans import PropertyValue

app, steps = sys.argv[1], sys.argv[2:] or ['ways', 'lists', 'toolbars', 'commands', 'menus', 'openmenus', 'free', 'pictures', 'modify', 'mouse', 'options', 'keyboard', 'keep', 'resets', 'leave']
MODULE = {'word': 'com.sun.star.text.TextDocument', 'excel': 'com.sun.star.sheet.SpreadsheetDocument', 'powerpoint': 'com.sun.star.presentation.PresentationDocument'}[app]
FORMATTING = 'private:resource/toolbar/' + {'word': 'textobjectbar', 'excel': 'formatobjectbar', 'powerpoint': 'pptformatting'}[app]
DRAWING = 'private:resource/toolbar/' + ('toolbar' if app == 'powerpoint' else 'drawbar')
BAR, MENU = 'private:resource/toolbar/', 'private:resource/menubar/menubar'
INI = os.path.expanduser('~/.config/paneless/office.ini')

# -- Office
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
lm = frame.LayoutManager
ui = new('com.sun.star.ui.ModuleUIConfigurationManagerSupplier').getUIConfigurationManager(MODULE)


def props(x):
    return {p.Name: p.Value for p in x}


def items(url):
    """what Office has in that toolbar"""
    s = ui.getSettings(url, False)
    return [props(s.getByIndex(i)) for i in range(s.getCount())]


def commands(url):
    return [d['CommandURL'] or '|' for d in items(url)]


def own():
    return {props(d).get('UIName'): props(d)['ResourceURL'] for d in ui.getUIElementsInfo(3) if 'custom_toolbar_' in props(d)['ResourceURL']}


def conf(path, name):
    a = PropertyValue()
    a.Name, a.Value = 'nodepath', '/org.openoffice.Office.' + path
    return new('com.sun.star.configuration.ConfigurationProvider').createInstanceWithArguments('com.sun.star.configuration.ConfigurationAccess', (a,)).getByName(name)


def ini(sec, key):
    c = configparser.ConfigParser(interpolation=None)
    c.read(INI)
    return c.get(sec, key, fallback=None)


# -- mouse and keyboard
X, T = ctypes.CDLL('libX11.so.6'), ctypes.CDLL('libXtst.so.6')
X.XOpenDisplay.restype = ctypes.c_void_p
X.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
X.XFlush.argtypes = [ctypes.c_void_p]
X.XStringToKeysym.restype = ctypes.c_ulong
T.XTestFakeMotionEvent.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_ulong]
T.XTestFakeButtonEvent.argtypes = T.XTestFakeKeyEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
D = X.XOpenDisplay(None)
Gdk.init([])
screen = Gdk.Screen.get_default()
K = screen.get_root_window().get_scale_factor()


def wait(s):
    end = time.time() + s
    while time.time() < end:
        while GLib.MainContext.default().iteration(False):
            pass
        time.sleep(0.02)


def move(x, y):
    T.XTestFakeMotionEvent(D, -1, round(x * K), round(y * K), 0)
    X.XFlush(D)
    wait(0.05)


def button(n, down):
    T.XTestFakeButtonEvent(D, n, down, 0)
    X.XFlush(D)
    wait(0.05)


def click(x, y, n=1, twice=False):
    move(x - 3, y); move(x, y)
    for _ in range(2 if twice else 1):
        button(n, 1); button(n, 0)
    wait(0.5)


def drag(x, y, x2, y2, ctrl=False):
    move(x, y); button(1, 1)
    for i in range(1, 7):                                                   # slowly at first, as a hand does: LibreOffice takes a handle only then
        move(x + (i if x2 > x else -i), y + (i if y2 > y else -i))
    for i in range(1, 11):
        move(x + (x2 - x) * i / 10, y + (y2 - y) * i / 10)
    wait(0.3)
    if ctrl:
        key('Control_L', 1); move(x2 + 1, y2); wait(0.2)
    button(1, 0)
    if ctrl:
        key('Control_L', 0)
    wait(0.7)


def key(name, down=None):
    c = X.XKeysymToKeycode(D, X.XStringToKeysym(name.encode()))
    for d in ((1, 0) if down is None else (down,)):
        T.XTestFakeKeyEvent(D, c, d, 0)
    X.XFlush(D)
    wait(0.08)


def press(combo):
    *mods, last = combo.split('+')
    mods = [{'ctrl': 'Control_L', 'alt': 'Alt_L', 'shift': 'Shift_L'}[m] for m in mods]
    for m in mods:
        key(m, 1)
    key(last)
    for m in mods[::-1]:
        key(m, 0)
    wait(0.4)


def write(text):
    for c in text:
        name = {' ': 'space'}.get(c, c)
        if c.isupper():
            key('Shift_L', 1)
        key(name)
        if c.isupper():
            key('Shift_L', 0)
    wait(0.2)


# -- windows
def titled(title):
    for w in reversed(screen.get_window_stack() or []):
        if name_of(w) == title:
            return w
    return None


def name_of(w):
    X.XFetchName.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_char_p)]
    s = ctypes.c_char_p()
    Gdk.error_trap_push()
    X.XFetchName(D, w.get_xid(), ctypes.byref(s))
    Gdk.error_trap_pop_ignored()
    return (s.value or b'').decode('utf-8', 'replace')


def there(title, s=6):
    end = time.time() + s
    while time.time() < end:
        w = titled(title)
        if w:
            wait(0.4)
            return w
        wait(0.1)
    return None


def corner(title):
    w = there(title)
    if w is None:
        raise SystemExit('FAIL no window "%s"' % title)
    e = w.get_frame_extents()
    return e.x, e.y


def at(title, x, y, **k):
    """a click in that window, in the places of the reference pictures"""
    ox, oy = corner(title)
    click(ox + x, oy + y, **k)


def tab(name):
    at('Customize', {'Toolbars': 38, 'Commands': 102, 'Options': 165}[name], 42)


def office():
    """the corner of what is inside Office's window"""
    w = next(w for w in screen.get_window_stack() if name_of(w) == frame.Title)
    o = w.get_origin()
    return o[-2], o[-1]


def bar_place(url, i):
    """the middle of button i of a toolbar of ours (25 px each, a line 8 px)"""
    ox, oy = office()
    rows = {lm.getElementPos(u).Y for u in [BAR + 'standardbar', FORMATTING, *own().values()] if lm.isElementVisible(u)}
    row = sorted(rows).index(lm.getElementPos(url).Y)
    x = 12 + lm.getElementPos(url).X
    for n, c in enumerate(items(url)):
        w = 25 if c['CommandURL'] else 8
        if n == i:
            return ox + x + w // 2, oy + 17 + 31 * row + 15
        x += w
    return ox + x + 4, oy + 17 + 31 * row + 15


bad = 0


def check(what, ok, said=''):
    global bad
    bad += not ok
    print('%-4s %s %s' % ('ok' if ok else 'FAIL', what, '' if ok and not said else '(%s)' % (said,)), flush=True)


def open_window():
    if not titled('Customize'):
        click(office()[0] + 300, office()[1] - 10); wait(0.5)
        press('alt+t'); wait(1); key('c'); there('Customize'); wait(0.6)


def bars():
    sys.path[:0] = ['/usr/lib/libreoffice/share/extensions/paneless-office/pythonpath']
    import paneless_customize as mc
    import paneless_options as mo
    return mc.Bars(mo.Settings(ctx, frame, app)).toolbars()


def bars_rows():
    return [t['name'] for t in bars()]


def bar_row(name, box=False):
    at('Customize', 24 if box else 60, 77 + 14 * bars_rows().index(name) + 7)


def close():
    if titled('Customize'):
        at('Customize', 325, 317)
        wait(0.6)


# -- the steps
def ways():
    close()
    click(office()[0] + 300, office()[1] - 10); wait(0.5)
    ox, oy = office()

    def look(name):
        got = there('Customize', 8)
        ours = os.popen('pgrep -fc "[o]ffice-options/customize.py"').read().strip() == '1'
        check('opens: ' + name, bool(got) and ours, 'window %s, ours %s' % (bool(got), ours))
        if got:
            key('Escape'); wait(0.8)
            check('Esc closes it', titled('Customize') is None)
    press('alt+t'); wait(1.5); key('c'); look('Tools > Customize...')
    press('alt+v'); wait(1.5); key('t'); wait(1.5); key('c'); look('View > Toolbars > Customize...')
    click(ox + 4 + 25 * 3, oy + 17 + 15, n=3); wait(1); key('c'); look('right click on a toolbar > Customize...')
    click(ox + 500, oy + 8, n=3); wait(1); key('c'); look('right click on the menu bar > Customize...')


def toolbars():
    open_window(); tab('Toolbars')
    was = lm.isElementVisible(DRAWING)
    bar_row('Drawing', True); wait(1)
    check('tick: Drawing goes %s' % ('away' if was else 'on'), lm.isElementVisible(DRAWING) != was)
    bar_row('Drawing'); key('space'); wait(0.6)
    check('space bar: Drawing is back', lm.isElementVisible(DRAWING) == was)
    name = 'Worksheet Menu Bar' if app == 'excel' else 'Menu Bar'
    bar_row(name, True)
    check('the menu bar stays', lm.isElementVisible(MENU))
    for t in bars():
        n, u = t['name'], t['url'].replace(BAR, '')
        if n not in ('Standard', 'Formatting', 'Drawing', name) and not t['own']:
            v = lm.isElementVisible(BAR + u)
            bar_row(n, True); wait(0.5)
            a = lm.isElementVisible(BAR + u)
            bar_row(n, True); wait(0.5)
            check('tick on and off: ' + n, (a, lm.isElementVisible(BAR + u)) == (not v, v), (v, a, lm.isElementVisible(BAR + u)))
    before = set(own())
    at('Customize', 304, 86); there('New Toolbar'); write('Test bar'); key('Return'); wait(1)
    check('New...: Office has the toolbar', set(own()) - before == {'Test bar'}, sorted(own()))
    check('New...: it is on the screen', lm.isElementVisible(own()['Test bar']))
    at('Customize', 304, 86); there('New Toolbar'); write('Test bar'); key('Return'); wait(0.8)
    check('New...: the same name again is refused', there('Microsoft ' + {'word': 'Word', 'excel': 'Excel', 'powerpoint': 'PowerPoint'}[app], 3) is not None and len(own()) == len(before) + 1)
    key('Return'); wait(0.4); key('Escape'); wait(0.5)
    bar_row('Test bar'); at('Customize', 304, 115); there('Rename Toolbar'); press('ctrl+a'); write('Other bar'); key('Return'); wait(1)
    check('Rename...', 'Other bar' in own() and 'Test bar' not in own(), sorted(own()))
    url = own()['Other bar']
    bar_row('Other bar'); at('Customize', 304, 145); wait(0.8); key('Escape'); wait(0.6)
    check('Delete, Cancel: still there', 'Other bar' in own())
    at('Customize', 304, 145); wait(0.8); key('Return'); wait(1)
    check('Delete, OK: gone, also from the window states', 'Other bar' not in own() and not lm.isElementVisible(url), sorted(own()))
    bar_row('Standard'); at('Customize', 304, 145); wait(0.4)
    check('Delete is grey for Standard', titled('Microsoft Word') is None and ui.hasSettings(BAR + 'standardbar'))


def make(name):
    """an empty toolbar of our own, made in the window"""
    open_window(); tab('Toolbars')
    if name not in own():
        at('Customize', 304, 86); there('New Toolbar'); write(name); key('Return'); wait(1)
    url = own()[name]
    for other in own().values():                                            # one row each is measured below: only this one
        (lm.showElement if other == url else lm.hideElement)(other)
    wait(0.3)
    if lm.isElementFloating(url) or lm.getElementPos(url).Y <= max(lm.getElementPos(u).Y for u in (BAR + 'standardbar', FORMATTING)):      # a new one lies free
        dock(url)
    wait(0.6)
    return url


def dock(url):
    """to a row of its own; one that is docked already is set free first, or LibreOffice leaves it where it is"""
    top = max(lm.getElementPos(u).Y for u in [BAR + 'standardbar', FORMATTING, *own().values()] if u != url and lm.isElementVisible(u) and not lm.isElementFloating(u))
    for y in (top + 1, top + 2, top + 3, top + 4):
        if not lm.isElementFloating(url):
            lm.floatWindow(url); wait(0.3)
        lm.dockWindow(url, uno.Enum('com.sun.star.ui.DockingArea', 'DOCKINGAREA_TOP'), Point(0, y)); wait(0.3)
        if lm.getElementPos(url).Y > top:
            return


def category(name):
    sys.path[:0] = ['/usr/lib/libreoffice/share/extensions/paneless-office/pythonpath']
    import paneless_customize as mc
    names = [c for c, _ in mc.CATEGORIES[app]]
    at('Customize', 60, 90); key('Home')
    for _ in range(names.index(name)):
        key('Down')
    wait(0.8)


def commands_():
    url = make('Mine')
    if commands(url):                                                       # left from an earlier run: empty again
        none = ui.createSettings()
        none.UIName = 'Mine'
        ui.replaceSettings(url, none); wait(0.5)
    tab('Commands'); category('File')
    ox, oy = corner('Customize')
    drag(ox + 200, oy + 88 + 22, *bar_place(url, 0))                      # the second line: Open...
    first = commands(url)
    check('drag onto the empty toolbar', len(first) == 1 and 'Open' in first[0], first)
    drag(ox + 200, oy + 88 + 66, *bar_place(url, 1))
    check('drag to its end', len(commands(url)) == 2 and commands(url)[0] == first[0], commands(url))
    x, y = bar_place(url, 0)
    drag(ox + 200, oy + 88 + 110, x - 8, y)                               # Save as Web Page...
    check('drag to its beginning', len(commands(url)) == 3 and commands(url)[1] == first[0], commands(url))
    n = len(commands(url))
    drag(ox + 200, oy + 88, ox + 200, oy + 300)
    check('let go elsewhere: nothing', len(commands(url)) == n)
    at('Customize', 200, 88 + 44, twice=True); wait(0.6)
    check('double click', len(commands(url)) == n + 1, commands(url))
    if app == 'word':
        for cat in ('Fonts', 'Styles', 'AutoText'):
            n = len(commands(url))
            category(cat); at('Customize', 200, 88, twice=True); wait(0.6)
            check('double click in ' + cat, len(commands(url)) == n + 1, commands(url)[-1] if len(commands(url)) else '')
    category('New Menu'); m = len(items(MENU))
    at('Customize', 200, 88, twice=True); wait(0.8)
    check('New Menu: in the menu bar', len(items(MENU)) == m + 1 and items(MENU)[-1]['Label'] == 'New Menu', [d['Label'] for d in items(MENU)])


def lists():
    """every category has its commands, each with a name a person can read"""
    bars()
    import paneless_customize as mc
    import paneless_options as mo
    b = mc.Bars(mo.Settings(ctx, frame, app))
    for c, _ in mc.CATEGORIES[app]:
        rows = b.commands(c)
        odd = [r['l'] for r in rows if not r['l'] or any(x in r['l'].lower() for x in ('paneless', '.uno:', 'libreoffice', 'paneless', '~', 'private:'))]
        check('%s: %d commands' % (c, len(rows)), (len(rows) > 0 or c == 'Macros') and not odd, odd[:5])


def menus():
    """a command into a menu, a menu of Office's own onto the menu bar"""
    open_window(); tab('Commands'); category('File')
    inside = lambda i: [props(x.getByIndex(n)).get('CommandURL', '|') for x in [ui.getSettings(MENU, False).getByIndex(i)] for x in [props(x)['ItemDescriptorContainer']] for n in range(x.getCount())]
    n, m = len(inside(1)), len(items(MENU))
    ox, oy = corner('Customize')
    fx, fy = office()
    drag(ox + 200, oy + 88 + 66, fx + 40, fy + 8)                           # Save onto Edit
    check('let go on Edit: at the end of that menu', len(inside(1)) == n + 1 and inside(1)[-1] == '.uno:Save', inside(1)[-2:])
    category('Built-in Menus')
    drag(ox + 200, oy + 88, fx + 500, fy + 8)
    check('a built-in menu onto the menu bar', len(items(MENU)) == m + 1, [d['Label'] for d in items(MENU)])
    at('Customize', 200, 88)
    tab('Toolbars'); bar_row('Worksheet Menu Bar' if app == 'excel' else 'Menu Bar'); at('Customize', 304, 174); wait(0.8); key('Return'); wait(1)
    check('Reset...: the menu bar as before', ui.isDefaultSettings(MENU) and len(inside(1)) == n)


def lines(*way):
    """the commands of a menu; way: the numbers of the menus it lies in"""
    s = ui.getSettings(MENU, False)
    for i in way:
        s = props(s.getByIndex(i))['ItemDescriptorContainer']
    return [props(s.getByIndex(i)).get('CommandURL') or '|' for i in range(s.getCount())]


def line(i, *way):
    """the middle of line i of the open Insert menu: lines of 19 px, separators of 10, the menu below its name"""
    ox, oy = office()
    y = oy + 18 + 3
    rows = lines(3, *way)
    for c in rows[:i]:
        y += 19 if c != '|' else 10
    return ox + 160, y + (9 if rows[i:i + 1] != ['|'] else 5)


INSERT = 111                                                                 # where that name stands in the menu bar


def shown(title):
    """the Insert menu open, whatever was before"""
    click(title[0] - 70, title[1]); click(*title); wait(0.4)


def reset_menus():
    tab('Toolbars'); bar_row('Worksheet Menu Bar' if app == 'excel' else 'Menu Bar'); at('Customize', 304, 174); wait(0.8); key('Return'); wait(1)


def openmenus():
    """menus stay open in Customize: a command goes to the very place where it is let go"""
    url = make('Mine')
    ox, oy = corner('Customize'); drag(ox + 100, oy + 10, ox + 500, oy + 10); wait(0.6)      # aside: the open menu would lie over the categories
    tab('Commands'); category('File')
    ox, oy = corner('Customize'); fx, fy = office()
    was, title = lines(3), (fx + INSERT, fy + 8)
    x, y = line(2)
    # from the list: over the name, which opens the menu, then down to the upper half of the third line
    move(ox + 200, oy + 88 + 66); button(1, 1)
    for p in ((ox + 190, oy + 100), (title[0], title[1] + 40), title, (x, y - 40), (x, y - 3)):
        move(*p); wait(0.4)
    button(1, 0); wait(1)
    check('let go before the third line of Insert', lines(3) == was[:2] + ['.uno:Save'] + was[2:], lines(3)[:5])
    drag(*line(2), line(0)[0], line(0)[1] - 6)
    check('dragged to the top of its menu', lines(3) == ['.uno:Save'] + was, lines(3)[:4])
    x, y = line(3)
    drag(*line(0), x, y + 6, ctrl=True)
    check('with Ctrl: a copy further down', lines(3) == ['.uno:Save'] + was[:3] + ['.uno:Save'] + was[3:], lines(3)[:6])
    n = len(commands(url))
    drag(*line(4), *bar_place(url, 0))                      # its other end may lie under the open menu
    check('out of the menu onto a toolbar', len(commands(url)) == n + 1 and commands(url)[0] == '.uno:Save' and lines(3) == ['.uno:Save'] + was, (commands(url), lines(3)[:6]))
    shown(title)
    click(*line(0)); at('Customize', 218, 240); wait(0.6); key('n'); wait(0.3); press('ctrl+a'); write('My words'); key('Return'); wait(1)
    s = props(props(ui.getSettings(MENU, False).getByIndex(3))['ItemDescriptorContainer'].getByIndex(0))
    check('Name: of a line', s['Label'] == 'My words', s)
    click(*line(1)); menu_key('g')
    check('Begin a Group in a menu', lines(3)[:3] == ['.uno:Save', '|', was[0]], lines(3)[:4])
    click(*line(2)); menu_key('g')
    check('Begin a Group again', lines(3) == ['.uno:Save'] + was, lines(3)[:4])
    drag(*line(0), fx + 700, fy + 420)
    check('off the menu: gone', lines(3) == was, lines(3)[:4])
    category('New Menu'); shown(title)
    drag(ox + 200, oy + 88, line(1)[0], line(1)[1] - 5)
    new = lines(3)
    check('New Menu inside a menu', len(new) == len(was) + 1 and 'CustomMenu' in new[1] and lines(3, 1) == [], (new[:4], (ox + 200, oy + 88), line(1)))
    shown(title); click(*line(1)); menu_key('d')
    check('Delete: the new menu gone', lines(3) == was, lines(3)[:4])
    sub_ = next(i for i, c in enumerate(was) if c != '|' and has(3, i))
    inner = lines(3, sub_)
    shown(title); edit = lines(1)
    x, y = line(sub_)
    move(x, y); button(1, 1)                                                 # a menu goes between the names of the menu bar
    for p in ((x, y - 20), (x - 20, fy + 40), (fx + 30, fy + 8), (fx + 29, fy + 8)):
        move(*p); wait(0.4)
    button(1, 0); wait(1)
    check('a menu from inside Insert onto the menu bar, whole', len(lines()) > 5 and lines(1) == inner and lines(2) == edit and was[sub_] not in lines(4), (lines(1), lines(4)))
    reset_menus()
    check('Reset...: the menus as before', ui.isDefaultSettings(MENU) and lines(3) == was)
    ox, oy = corner('Customize'); drag(ox + 100, oy + 10, ox - 300, oy + 10); wait(0.6)


def has(*way):
    s = ui.getSettings(MENU, False)
    for i in way[:-1]:
        s = props(s.getByIndex(i))['ItemDescriptorContainer']
    return props(s.getByIndex(way[-1])).get('ItemDescriptorContainer') is not None


def free():
    """a new toolbar lies free beside the window; its title moves it, docks it at the top and frees it again"""
    open_window(); tab('Toolbars')
    for u in own().values():
        lm.hideElement(u)
    if 'Free bar' not in own():
        at('Customize', 304, 86); there('New Toolbar'); write('Free bar'); key('Return'); wait(1.2)
    url = own()['Free bar']
    check('a new toolbar lies free', lm.isElementVisible(url) and lm.isElementFloating(url))
    e, c = titled('Free bar').get_frame_extents(), titled('Customize').get_frame_extents()
    check('beside the Customize window', e.x >= c.x + c.width and c.y <= e.y < c.y + c.height, ((e.x, e.y), (c.x, c.y, c.width, c.height)))
    tab('Commands'); category('File'); ox, oy = corner('Customize')
    for i in range(3):
        e = titled('Free bar').get_frame_extents()
        drag(ox + 200, oy + 88 + 66, e.x + e.width - 8, e.y + 38)
    check('commands dropped on it', commands(url) == ['.uno:Save'] * 3, commands(url))
    e = titled('Free bar').get_frame_extents()
    drag(e.x + 25, e.y + 10, e.x + 25, e.y + 110)
    f = titled('Free bar').get_frame_extents()
    check('moved by its title', (f.x, f.y - e.y) == (e.x, 100), ((e.x, e.y), (f.x, f.y)))
    fx, fy = office()
    drag(f.x + 25, f.y + 10, fx + 60, fy + 17 + 20); wait(0.6)              # onto the toolbars
    check('docked by dragging it to the top', not lm.isElementFloating(url) and lm.isElementDocked(url), lm.getElementPos(url).Y)
    dock(url); wait(0.8)                                                     # to the beginning of a row, where bar_place() counts from
    x, y = bar_place(url, 0)
    drag(x - 17, y, fx + 60, fy + 400); wait(0.6)                          # beside the Customize window, not below it
    check('its handle frees it again', lm.isElementFloating(url))
    e = titled('Free bar')
    if e:
        e = e.get_frame_extents(); click(e.x + e.width - 11, e.y + 10); wait(0.6)
    check('its cross puts it away', not lm.isElementVisible(url))
    ui.removeSettings(url); ui.store()


def pictures():
    """each of the 42 pictures of Change Button Image"""
    url = make('Mine')
    open_window(); tab('Commands')
    if not commands(url):
        category('File'); at('Customize', 200, 88 + 22, twice=True); wait(0.6)
    click(*bar_place(url, 0)); c = commands(url)[0]; seen = set()
    im = ui.getImageManager()

    def now():
        a, b = PropertyValue(), PropertyValue()
        a.Name, a.Value, b.Name, b.Value = 'URL', 'file:///tmp/customize-test.png', 'MimeType', 'image/png'
        new('com.sun.star.graphic.GraphicProvider').storeGraphic(im.getImages(0, (c,))[0], (a, b))
        return open('/tmp/customize-test.png', 'rb').read()
    old = now()
    for i in range(42):
        at('Customize', 218, 240); wait(0.4); key('b'); wait(0.4);
        for _ in range(i // 6):
            key('Down')
        for _ in range(i % 6):
            key('Right')
        key('Return'); wait(0.6)
        seen.add(now())
    check('Change Button Image: 42 different pictures', len(seen) == 42 and old not in seen, len(seen))
    menu_key('s'); check('Reset Button Image', now() == old)


def menu_key(letters):
    """Modify Selection, then the letters of its lines"""
    at('Customize', 218, 240); wait(0.6)
    for c in letters:
        key(c); wait(0.3)
    wait(0.8)


def modify():
    url = make('Mine')
    open_window(); tab('Commands')
    while len(commands(url)) < 3:
        category('File'); at('Customize', 200, 88 + 22 * (1 + len(commands(url))), twice=True); wait(0.6)
    click(*bar_place(url, 1))
    c, first = commands(url)[1], items(url)[1]
    menu_key('t'); check('Text Only (Always)', items(url)[1]['Style'] == 2048, items(url)[1])
    menu_key('a'); check('Image and Text', items(url)[1]['Style'] == 2048 | 128, items(url)[1])
    menu_key('o'); check('Text Only (in Menus)', items(url)[1]['Style'] == 128, items(url)[1])
    menu_key('u'); check('Default Style', items(url)[1]['Style'] == 0, items(url)[1])
    menu_key('g'); check('Begin a Group', commands(url)[1:3] == ['|', c], commands(url))
    menu_key('g'); check('Begin a Group again', commands(url)[1] == c and '|' not in commands(url)[:3], commands(url))
    im = ui.getImageManager()
    def size():
        g = im.getImages(0, (c,))[0]
        if g is None:
            return b''
        a, b = PropertyValue(), PropertyValue()
        a.Name, a.Value, b.Name, b.Value = 'URL', 'file:///tmp/customize-test.png', 'MimeType', 'image/png'
        new('com.sun.star.graphic.GraphicProvider').storeGraphic(g, (a, b))
        return open('/tmp/customize-test.png', 'rb').read()
    old = size()
    menu_key('b'); wait(0.5); key('Right'); key('Return'); wait(1)
    check('Change Button Image', size() != old, len(size()))
    menu_key('s'); check('Reset Button Image', size() == old, len(size()))
    menu_key('e'); there('Button Editor'); at('Button Editor', 321, 116); at('Button Editor', 80, 100); at('Button Editor', 324, 53); wait(1)
    check('Edit Button Image...', size() not in (old, b''), len(size()))
    menu_key('c'); menu_key('s'); menu_key('p'); wait(0.5)
    check('Copy and Paste Button Image', size() not in (old, b''), len(size()))
    at('Customize', 218, 240); wait(0.6); key('n'); wait(0.3); press('ctrl+a'); write('My words'); key('Return'); wait(1)
    check('Name:', items(url)[1]['Label'] == 'My words', items(url)[1])
    menu_key('r'); check('Reset', (items(url)[1]['Label'], items(url)[1]['Style']) == (first['Label'], first['Style']) and size() == old, (first, items(url)[1]))
    n = len(commands(url))
    menu_key('d'); check('Delete', len(commands(url)) == n - 1 and c not in commands(url), commands(url))


def resets():
    """Reset of one button: one that has words only (a font, else New...), and one of Standard with words of our own"""
    open_window()
    url = make('Words')
    tab('Commands'); category('Fonts' if app == 'word' else 'File'); at('Customize', 200, 88, twice=True); wait(0.6)
    std = BAR + 'standardbar'
    n = next(i for i, d in enumerate(items(std)) if d['CommandURL'] and i)
    for u, i in ((url, 0), (std, n)):
        old = items(u)[i]
        click(*bar_place(u, i)); at('Customize', 218, 240); wait(0.6); key('n'); wait(0.3); press('ctrl+a'); write('My words'); key('Return'); wait(1)
        new = items(u)[i]
        menu_key('a'); menu_key('r')
        check('Reset after another name: ' + repr(old['Label']), new['Label'] == 'My words' and (items(u)[i]['Label'], items(u)[i]['Style']) == (old['Label'], old['Style']) and (u == std or bool(old['Label'])), (old, new, items(u)[i]))


def mouse():
    url = make('Mine')                                                      # emptied, then pictures only: every button is 25 px wide
    none = ui.createSettings()
    none.UIName = 'Mine'
    ui.replaceSettings(url, none); wait(0.8)
    tab('Commands'); category('File')
    for row in (1, 3, 5):                                                   # Open, Save, Save as Web Page
        if len(commands(url)) < 3:
            at('Customize', 200, 88 + 22 * row, twice=True); wait(0.6)
    a = commands(url)
    drag(*bar_place(url, 0), bar_place(url, 1)[0] + 9, bar_place(url, 1)[1])
    b = commands(url)
    check('drag a button to the right', b[:2] == [a[1], a[0]], (a, b, [(n, lm.isElementVisible(u), lm.isElementFloating(u), lm.getElementPos(u).X, lm.getElementPos(u).Y) for n, u in own().items()], office(), bar_place(url, 0)))
    drag(*bar_place(url, 0), *bar_place(url, len(b)), ctrl=True)
    c = commands(url)
    check('with Ctrl: a copy', c == b + [b[0]], c)
    ox, oy = office()
    drag(*bar_place(url, len(c) - 1), ox + 560, oy + 300)
    check('off the toolbar: gone', commands(url) == b, commands(url))
    std = commands(BAR + 'standardbar')
    drag(*bar_place(url, 0), *bar_place(BAR + 'standardbar', 1), ctrl=True)
    check('copied to Standard', len(commands(BAR + 'standardbar')) == len(std) + 1, commands(BAR + 'standardbar')[:4])
    tab('Toolbars'); bar_row('Standard'); at('Customize', 304, 174); wait(0.8); key('Return'); wait(1)
    check('Reset...: Standard as before', commands(BAR + 'standardbar') == std and ui.isDefaultSettings(BAR + 'standardbar'))
    bar_row('Worksheet Menu Bar' if app == 'excel' else 'Menu Bar'); at('Customize', 304, 174); wait(0.8); key('Return'); wait(1)
    check('Reset...: the menu bar as before', ui.isDefaultSettings(MENU))


def options():
    open_window(); tab('Options')
    y = lambda: (lm.getElementPos(BAR + 'standardbar').Y, lm.getElementPos(FORMATTING).Y)
    for name, place, ask in (('share one row', 87, lambda: y()[0] == y()[1]), ('Large icons', 196, lambda: conf('Common/Misc', 'SymbolSet') == 1),
                             ('List font names in their font', 215, lambda: conf('Common/Font/View', 'ShowFontBoxWYSIWYG')),
                             ('Show ScreenTips', 235, lambda: conf('Common/Help', 'Tip')),
                             ('shortcut keys in ScreenTips', 254, lambda: ini('tips', 'shortcuts') == 'yes')):
        if app == 'excel' and place == 254:
            continue
        was = ask()
        at('Customize', 60, place); wait(0.6); a = ask()
        at('Customize', 60, place); wait(0.6); b = ask()
        check(name, (a, b) == (not was, was), (was, a, b))
    at('Customize', 180, 277); wait(0.4)
    seen = []
    for _ in range(3):
        key('Down'); wait(0.3)
        seen.append(ini('menus', 'animation'))
    key('Return'); wait(0.5); seen.append(ini('menus', 'animation'))
    check('Menu animations', seen[-1] in ('random', 'unfold', 'slide'), seen)
    at('Customize', 180, 277); wait(0.4); key('Home'); key('Return'); wait(0.4)
    check('Menu animations: (None)', ini('menus', 'animation') == 'none', ini('menus', 'animation'))


def key_command(code, mods):
    e = KeyEvent()
    e.KeyCode, e.Modifiers = code, mods
    for t in (ui.getShortCutManager(), new('com.sun.star.ui.GlobalAcceleratorConfiguration')):
        try:
            return t.getCommandByKeyEvent(e)
        except Exception:
            pass
    return None


def keyboard():
    if app != 'word':
        return
    open_window(); at('Customize', 245, 317); there('Customize Keyboard')
    N = 'Customize Keyboard'
    old = {k: key_command(*k) for k in ((776, 3), (515, 2))}                   # Ctrl+Shift+F9 is free, Ctrl+D is Word's own
    at(N, 180, 60); key('Home')
    at(N, 80, 153); press('ctrl+shift+F9')
    at(N, 328, 102); wait(0.6)
    c = key_command(776, 3)
    check('Assign: Ctrl+Shift+F9', bool(c) and c.startswith(('.uno:', 'paneless')), c)
    at(N, 200, 151); key('End'); at(N, 328, 127); wait(0.6)                   # the last one: Ctrl+F4 closes a document too
    check('Remove', key_command(776, 3) in (None, 'paneless.office:Nothing'), key_command(776, 3))
    at(N, 80, 153); press('ctrl+shift+F9'); at(N, 328, 102); wait(0.5)
    at(N, 80, 153); press('ctrl+d'); at(N, 328, 102); wait(0.5)
    check('Assign: Ctrl+D, which had a command', old[515, 2] != key_command(515, 2) == c, (old, key_command(515, 2)))
    at(N, 328, 152); wait(0.8); press('alt+y'); wait(1)
    check('Reset All...: both as before', {k: key_command(*k) for k in old} == old, (old, {k: key_command(*k) for k in old}))
    at(N, 328, 59); wait(1.5)
    check('Close', titled(N) is None and titled('Customize') is not None)


def keep():
    url = make('Kept bar')
    tab('Commands'); category('File'); at('Customize', 200, 88, twice=True); wait(0.8)
    check('an own toolbar for the next start', len(commands(url)) > 0, commands(url))
    close()


def leave():
    """a copied button picture must not hold Office up when the window closes, and stays on the clipboard"""
    url = make('Mine'); tab('Commands'); category('File')
    at('Customize', 200, 88 + 22, twice=True); wait(0.6)
    click(*bar_place(url, 0)); menu_key('c'); wait(0.5)
    at('Customize', 325, 317)
    end = time.time() + 20
    while titled('Customize') and time.time() < end:
        wait(0.05)
    t = time.time()
    while not titled('Customize') and time.time() < t + 20:                 # Office takes the keys again when the window is over for it
        press('alt+t'); wait(0.2); key('c'); wait(0.3)
    took = time.time() - t
    close()
    check('after a copied picture Office answers at once', took < 2, round(took, 1))
    wait(12)
    check('the picture is still on the clipboard', Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_is_image_available())


def kept():
    u = own().get('Kept bar')
    check('after a restart: there, filled and on the screen', bool(u) and len(commands(u)) > 0 and lm.isElementVisible(u))
    press('alt+v'); wait(0.5); key('t'); wait(1)


# a window as wide as Standard and Formatting: every other toolbar then has a row of its own (in a maximized one LibreOffice puts it beside them)
top = next((w for w in screen.get_window_stack() or [] if any('Microsoft ' + n in name_of(w) for n in ('Word', 'Excel', 'PowerPoint'))), None)
if top is not None:
    top.unmaximize(); wait(1); top.move_resize(20, 20, 830, 660); wait(1)

for s in steps:
    print('--', app, s, flush=True)
    globals().get(s + '_', globals().get(s))()
print('FAILED %d' % bad if bad else 'all right')
sys.exit(bool(bad))
