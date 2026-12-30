"""Taskpads of an own console (mmc.exe): the view with its tasks, the tabs below it, and the New Taskpad View and New Task wizards.

Sizes and colours come from the pages TP_H_001.HTM and TP_V_001.HTM inside mmc.exe, texts and layouts from mmcndmgr.dll, the
symbols from its symbol font (tools/make_symbols.py). A taskpad is a plain dict, saved with the console:
  id name desc style(horizontal|vertical|none) size(small|medium|large) tips one(this item only) default path type tasks
A task: name desc symbol kind(menu|shell|favorite) and: source(list|tree) path command / command params dir run / favorite.
"""
import os
import paneless_scheme
import re
import shlex
import subprocess
import sys

import cairo
import tpl                                              # noqa: F401  (puts cpl2 on the path, behind our own folder)
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, Pango, PangoCairo
from paneless_menu import popup_at

import mmc
import w2kdlg
import w2kicons
import w2kui
import wizard97

HERE = os.path.normpath(os.path.join(w2kicons.ICON_DIR, '..'))
SIZES = (('small', 'Small'), ('medium', 'Medium'), ('large', 'Large'))
SHARE = {'horizontal': {'small': 0.25, 'medium': 0.47, 'large': 0.68}, 'vertical': {'small': 0.21, 'medium': 0.45, 'large': 0.58}}
STYLES = {'vertical': 4147, 'horizontal': 4148, 'none': 4149}
SAYS = {'vertical': 'Best for long lists', 'horizontal': 'Best for multiple column lists', 'none': 'Best for tasks that are not connected to list items'}
RUN = ('Normal window', 'Minimized', 'Maximized')
_symbols, _pictures = [], {}


def symbols():
    if not _symbols:
        try:
            with open(os.path.join(HERE, 'symbols', 'symbols.tsv'), encoding='utf-8') as f:
                _symbols.extend(tuple(l.rstrip('\n').split('\t')) for l in f if l.strip())
        except OSError:
            pass
    return _symbols


def symbol(code, color=(0, 0, 0)):
    """The picture of a symbol in this colour"""
    sc = w2kicons._scale()
    if (code, color) not in _pictures:
        p = os.path.join(HERE, 'symbols', '32@2' if sc == 2 else '32', re.sub('[^0-9a-f]', '', code) + '.png')
        try:
            m = cairo.ImageSurface.create_from_png(p)
        except (OSError, cairo.Error):
            m = cairo.ImageSurface(cairo.FORMAT_ARGB32, 32 * sc, 32 * sc)
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 32 * sc, 32 * sc)
        cr = cairo.Context(s)
        cr.set_source_rgb(*color)
        cr.mask_surface(m, 0, 0)
        s.set_device_scale(sc, sc)
        _pictures[code, color] = s
    return _pictures[code, color]


def bitmap(name):
    """A picture of the CD (share .../mmc), doubled exactly at 2x"""
    sc = w2kicons._scale()
    try:
        pb = GdkPixbuf.Pixbuf.new_from_file(os.path.join(HERE, 'mmc', name + '.png'))
    except GLib.Error:
        return None
    if sc != 1:
        pb = pb.scale_simple(pb.get_width() * sc, pb.get_height() * sc, GdkPixbuf.InterpType.NEAREST)
    return Gdk.cairo_surface_create_from_pixbuf(pb, sc, None)


# ---------------------------------------------------------------------------------- commands of an item
def commands(con, view=None, scope=False):
    """[(name, call, may it be used now)] of what the Action menu offers for this view, submenus as 'All Tasks->...'"""
    keep = con.view
    con.view = view or keep
    con.plain = True
    try:
        items = con.action_items(scope)
    finally:
        con.view, con.plain = keep, False
    out = []

    def walk(rows, before):
        for it in rows:
            if it is mmc.SEP or it is None or not it[0].strip():
                continue
            name = before + it[0].replace('__', '\0').replace('_', '').replace('\0', '_').split('\t')[0].rstrip('.')
            if isinstance(it[1], list):
                walk(it[1], name + '->')
            else:
                out.append((name, it[1], bool(it[2]) and it[1] is not None))
    walk(items, '')
    return out


def fields(con):
    """The columns of the list and what the selected line has in them: a task can hand them on as $COL<n>"""
    v = con.view if con is not None else None
    if not isinstance(v, mmc.ListView) or v.selected() is None:
        return []
    m, it = v.tv.get_selection().get_selected()
    return [str(m[it][i + 1] or '') for i in range(len(v.columns))]


def run_shell(parent, t, con=None):
    """A task with a command line: the names of Start > Run, a file, a folder or an address"""
    import taskui
    cmd = os.path.expandvars(t.get('command', '').strip()).strip('"')
    try:
        args = [a for a in re.findall(r'"([^"]*)"|(\S+)', t.get('params', ''))]
        col = fields(con)                               # put in after the line was split: a value stays one argument
        args = [re.sub(r'\$COL<(\d+)>', lambda m: col[int(m[1])] if int(m[1]) < len(col) else '', a or b) for a, b in args]
        real = _path(cmd)
        if real and not (os.access(real, os.X_OK) and os.path.isfile(real)):
            argv = ['xdg-open', real]
        elif re.match(r'(?i)(https?|ftp|mailto):', cmd):
            argv = ['xdg-open', cmd]
        elif real:
            argv = [real] + args
        else:
            known = taskui.as_command(cmd, '')
            argv = (shlex.split(known) if known != cmd else [cmd]) + args
        where = _path(t.get('dir', '').strip().strip('"')) or os.path.expanduser('~')
        ctx = Gdk.Display.get_default().get_app_launch_context()
        ctx.set_timestamp(Gtk.get_current_event_time())
        env = dict(os.environ, DESKTOP_STARTUP_ID=ctx.get_startup_notify_id(Gio.AppInfo.create_from_commandline(argv[0], None, 0), []) or '')
        p = subprocess.Popen(argv, cwd=where if os.path.isdir(where) else None, env=env, stdin=subprocess.DEVNULL, start_new_session=True)
        GLib.child_watch_add(GLib.PRIORITY_DEFAULT, p.pid, lambda *_: None)
        return True
    except (OSError, ValueError, GLib.Error):
        w2kui.msgbox(parent, "Cannot find the file '%s' (or one of its components). Make sure the path and filename are correct and that all required "
                     'libraries are available.' % cmd, cmd, 'error')
        return False


def _path(p):
    """C:\\... or a path of this computer -> the real file, '' when there is none"""
    if not p:
        return ''
    if re.match(r'(?i)[a-z]:[\\/]|\\\\|%', p):
        if '/usr/lib/paneless-explorer' not in sys.path:
            sys.path.append('/usr/lib/paneless-explorer')
        try:
            import shellns
            q = shellns.path_of(shellns.parse_address(p) or '')
        except Exception:                               # Explorer is not there: only real paths then
            q = ''
        return q or ''
    p = os.path.expanduser(p)
    return p if os.path.isabs(p) and os.path.exists(p) else ''


# ---------------------------------------------------------------------------------- the view
class TaskButton(Gtk.EventBox):
    """A symbol with its name below; blue and underlined under the pointer"""

    def __init__(self, pad, task, width):
        super().__init__()
        self.pad, self.task, self.hot, self.on = pad, task, False, None
        self.set_can_focus(True)
        self.set_size_request(width, -1)
        self.set_valign(Gtk.Align.START)
        self.set_visible_window(False)
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.img, self.lab = Gtk.Image(), Gtk.Label(justify=Gtk.Justification.CENTER)
        self.lab.set_line_wrap(True)
        self.lab.set_max_width_chars(max(8, width // 7))
        self.lab.set_margin_bottom(12)
        v.pack_start(self.img, False, False, 0)
        v.pack_start(self.lab, False, False, 2)
        self.add(v)
        if pad.pad.get('tips') and task.get('desc'):
            self.set_tooltip_text(task['desc'])
        self.connect('enter-notify-event', lambda *_: self.look(True))
        self.connect('leave-notify-event', lambda *_: self.look(False))
        self.connect('button-release-event', lambda _w, ev: ev.button == 1 and self.go())
        self.connect('button-press-event', lambda _w, ev: ev.button == 1 and (self.grab_focus(), True)[1])
        self.connect('key-press-event', lambda _w, ev: ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_space) and self.go())
        self.connect('focus-in-event', lambda *_: self.look(self.hot))
        self.connect('focus-out-event', lambda *_: self.look(self.hot))
        self.connect('draw', self._focus)
        self.set_on(True)

    def _focus(self, _w, cr):
        if self.has_focus():
            a, o = self.lab.get_allocation(), self.get_allocation()
            paneless_scheme.paint(cr, "WindowText")
            cr.set_line_width(1)
            cr.set_dash([1, 1])
            cr.rectangle(a.x - o.x + 0.5, a.y - o.y + 0.5, a.width - 1, a.height - 13)
            cr.stroke()
        return False

    def set_on(self, on):
        if on != self.on:
            self.on = on
            self.look(self.hot)

    def look(self, hot):
        self.hot = hot
        blue = hot and self.on
        c = (0, 0, 1) if blue else (0, 0, 0) if self.on else (0xD4 / 255, 0xD0 / 255, 0xC8 / 255)
        self.img.set_from_surface(symbol(self.task.get('symbol', '21'), c))
        self.lab.set_markup('<span foreground="#%02x%02x%02x"%s>%s</span>' % (*(round(v * 255) for v in c), ' underline="single"' if blue else '',
                                                                               GLib.markup_escape_text(self.task['name'])))
        w = self.get_window()
        if w is not None:
            w.set_cursor(Gdk.Cursor.new_from_name(self.get_display(), 'pointer') if blue else None)
        return False

    def go(self):
        if self.on:
            self.pad.con.run_task(self.task)
        return True


class Split(Gtk.Fixed):
    """The list and the tasks, one below or beside the other. It fits into any size: a window of the console can be made small."""

    def __init__(self, style, share):
        super().__init__()
        self.across, self.share = style == 'vertical', share

    def do_get_preferred_width(self):
        return 60, 60

    def do_get_preferred_height(self):
        return 60, 60

    def do_size_allocate(self, a):
        self.set_allocation(a)
        kids = self.get_children()
        n = int((a.width if self.across else a.height) * self.share) if len(kids) > 1 else 0
        for i, k in enumerate(kids):
            k.get_preferred_size()
            r = Gdk.Rectangle()
            r.x, r.y, r.width, r.height = a.x, a.y, a.width, a.height
            if len(kids) > 1:
                at, size = (0, n) if i == 0 else (n + 10, (a.width if self.across else a.height) - n - 10)
                if self.across:
                    r.x, r.width = a.x + at, max(1, size)
                else:
                    r.y, r.height = a.y + at, max(1, size)
            k.size_allocate(r)


class Taskpad(Gtk.EventBox):
    """The white page: title, line, description, list and tasks"""

    def __init__(self, con, pad, view):
        super().__init__()
        self.con, self.pad, self.view = con, pad, view
        self.get_style_context().add_class('w2k-white')
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        v.set_margin_start(15)
        v.set_margin_end(15)
        v.set_margin_top(10)
        v.set_margin_bottom(8)
        self.add(v)
        t = Gtk.Label(xalign=0, yalign=0)
        t.set_markup('<span font_family="Tahoma" size="%d">%s</span>' % (17 * Pango.SCALE, GLib.markup_escape_text(pad['name'])))
        t.set_ellipsize(Pango.EllipsizeMode.END)
        t.set_size_request(-1, 30)
        v.pack_start(t, False, False, 0)
        line = Gtk.DrawingArea()
        line.set_size_request(-1, 1)
        line.connect('draw', lambda _w, cr: (paneless_scheme.paint(cr, "WindowText"), cr.paint(), False)[2])
        v.pack_start(line, False, False, 0)
        d = Gtk.Label(label=pad.get('desc', ''), xalign=0)
        d.set_ellipsize(Pango.EllipsizeMode.END)
        d.set_margin_top(4)
        d.set_margin_bottom(7)
        v.pack_start(d, False, False, 0)
        self.body = Split(pad['style'], SHARE.get(pad['style'], {}).get(pad['size'], 0))
        v.pack_start(self.body, True, True, 0)
        if pad['style'] != 'none':
            self.body.put(view.widget, 0, 0)
        self.buttons = []
        self.sw = Gtk.ScrolledWindow()
        self.sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        self.sw.set_shadow_type(Gtk.ShadowType.NONE)
        self.sw.add(self._tasks())
        self.sw.get_child().get_style_context().add_class('w2k-white')
        self.body.put(self.sw, 0, 0)
        self.update()

    def _tasks(self):
        tasks, words = self.pad['tasks'], not self.pad.get('tips')
        g = Gtk.Grid()
        g.set_column_spacing(2)
        per = 1 if words else 2 if self.pad['style'] == 'vertical' else 4
        w = 100 if words or self.pad['style'] == 'vertical' else 123
        for i, t in enumerate(tasks):
            b = TaskButton(self, t, w)
            self.buttons.append(b)
            g.attach(b, i % per * (2 if words else 1), i // per, 1, 1)
            if words:
                l = Gtk.Label(label=t.get('desc', ''), xalign=0, yalign=0)
                l.set_line_wrap(True)
                l.set_hexpand(True)
                l.set_margin_top(8)
                l.set_margin_start(6)
                g.attach(l, 1, i, 1, 1)
        return g

    def update(self):
        try:
            now = {n: on for n, _c, on in commands(self.con)}
        except Exception:                               # a snap-in without its data yet
            now = {}
        for b in self.buttons:
            t = b.task
            b.set_on(t['kind'] != 'menu' or t.get('source') == 'tree' or bool(now.get(t['command'])))


class Tabs(Gtk.DrawingArea):
    """The slanted tabs below a taskpad: Normal and the taskpads of the item"""

    def __init__(self, names, current, picked):
        super().__init__()
        self.names, self.current, self.picked, self.spots = names, current, picked, []
        self.set_size_request(-1, 20)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect('draw', self._draw)
        self.connect('button-press-event', self._press)

    def _draw(self, w, cr):
        W = w.get_allocated_width()
        paneless_scheme.paint(cr, "ButtonFace")
        cr.paint()
        cr.set_line_width(1)
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        x, self.spots = 4, []
        lay = []
        for i, n in enumerate(self.names):
            la = w.create_pango_layout(n)
            tw = la.get_pixel_size()[0]
            lay.append((x, tw + 26, la))
            self.spots.append((x + 4, x + tw + 22, i))
            x += tw + 17
        for i in [k for k in range(len(lay)) if k != self.current][::-1] + [self.current]:
            x, tw, la = lay[i]
            on = i == self.current
            pts = ((x + .5, .5), (x + 8.5, 17.5), (x + tw - 8.5, 17.5), (x + tw - .5, .5))
            cr.move_to(*pts[0])
            for p in pts[1:]:
                cr.line_to(*p)
            cr.close_path()
            paneless_scheme.paint(cr, 'Window' if on else 'ButtonFace')
            cr.fill()
            paneless_scheme.paint(cr, "WindowText")
            cr.move_to(*pts[0])
            for p in pts[1:]:
                cr.line_to(*p)
            cr.stroke()
            cr.move_to(x + 13, 2)
            cr.set_antialias(cairo.ANTIALIAS_DEFAULT)
            PangoCairo.show_layout(cr, la)
            cr.set_antialias(cairo.ANTIALIAS_NONE)
        paneless_scheme.paint(cr, "WindowText")
        a, tw, _l = lay[self.current]
        for x0, x1 in ((0, a + 1), (a + tw - 1, W)):
            cr.move_to(x0, .5)
            cr.line_to(x1, .5)
        cr.stroke()
        return False

    def _press(self, _w, ev):
        hit = next((i for a, b, i in self.spots if a <= ev.x < b), None)
        if ev.button == 1 and hit is not None and hit != self.current:
            self.picked(hit)
        return True


# ---------------------------------------------------------------------------------- pages both the wizards and the property sheets use
def preview(p, st, size, tips):
    kind = 6 if st == 'none' else (0 if st == 'horizontal' else 8) + (0 if tips else 3) + {'large': 0, 'medium': 1, 'small': 2}[size]
    s = bitmap(str(216 + (kind if st != 'none' else 6 + (not tips))))
    if s is not None:
        p.w[4092].set_from_surface(s)
        p.w[4092].set_halign(Gtk.Align.START)
        p.w[4092].set_valign(Gtk.Align.START)


def style_page(p, pad):
    """Taskpad Display (1084) and General (1057): connects the page; returns read() -> (style, size, tips)"""
    for st, cid in STYLES.items():
        p.check(cid, pad['style'] == st)
    p.check(4150, bool(pad.get('tips')))
    p.check(4151, not pad.get('tips'))
    p.combo(4152, SIZES, pad['size'])

    def read():
        st = next(s for s, c in STYLES.items() if p.check(c))
        return st, p.w[4152].get_active_id() or 'medium', p.check(4150)

    def show(*_):
        st, size, tips = read()
        preview(p, st, size, tips)
        p.text(4033, SAYS[st])
        p.sensitive(4152, st != 'none')
    for c in (4147, 4148, 4149, 4150, 4151):
        p.w[c].connect('toggled', show)
    p.w[4152].connect('changed', show)
    show()
    return read


def target_page(p, pad):
    p.check(4146, bool(pad.get('one')))
    p.check(4128, not pad.get('one'))
    p.check(4129, bool(pad.get('default')))
    p.w[4128].connect('toggled', lambda *_: p.sensitive(4129, p.check(4128)))
    p.sensitive(4129, p.check(4128))
    return lambda: {'one': p.check(4146), 'default': p.check(4146) or p.check(4129)}


def icon_page(p, code):
    """Task Icon (1075, 1082): every symbol, and what it stands for. Returns read() -> code"""
    old = p.outer[4113]
    r = old._w2k_rect
    p.remove(old)
    m = Gtk.ListStore(object, str, str, str)
    for c, a, b in symbols():
        m.append([symbol(c), c, a, b])
    iv = Gtk.IconView(model=m)
    cell = Gtk.CellRendererPixbuf()
    iv.pack_start(cell, False)
    iv.set_cell_data_func(cell, lambda _l, ce, mo, it, _d: ce.set_property('surface', mo[it][0]), None)
    iv.set_item_padding(3)
    iv.set_row_spacing(2)
    iv.set_column_spacing(2)
    iv.set_margin(2)
    iv.set_selection_mode(Gtk.SelectionMode.BROWSE)
    sw = w2kui.white_scroller(iv)
    sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    sw._w2k_rect = r
    sw.set_size_request(r[2], r[3])
    p.put(sw, r[0], r[1])
    p.w[4113], p.outer[4113] = iv, sw

    def said(*_):
        s = iv.get_selected_items()
        p.text(4003, m[s[0]][2] if s else '')
        p.w[4004].get_buffer().set_text(m[s[0]][3] if s else '')
    iv.connect('selection-changed', said)
    at = next((x.path for x in m if x[1] == code), None)
    if at is not None:
        iv.select_path(at)
        GLib.idle_add(lambda: (iv.set_cursor(at, None, False), iv.scroll_to_path(at, False, 0, 0), False)[2])
    return lambda: m[iv.get_selected_items()[0]][1] if iv.get_selected_items() else ''


def arrow():
    """The black triangle of a button that opens a menu"""
    a = Gtk.DrawingArea()
    a.set_size_request(4, 7)
    a.set_halign(Gtk.Align.CENTER)
    a.set_valign(Gtk.Align.CENTER)

    def draw(_w, cr):
        paneless_scheme.paint(cr, "WindowText")
        for i in range(4):
            cr.rectangle(i, i, 1, 7 - 2 * i)
        cr.fill()
        return False
    a.connect('draw', draw)
    return a


def shell_page(p, t, parent, con):
    """Command line (1076, 1080). Returns read() -> dict"""
    for cid, k in ((4052, 'command'), (4053, 'params'), (4060, 'dir')):
        p.text(cid, t.get(k, ''))
    p.combo(4058, RUN[:1], RUN[0])                      # the window opens as the program wants: only this one is true here
    cols = [c[0] for c in con.view.columns] if isinstance(con.view, mmc.ListView) else []

    def insert(i):
        e = p.w[4053]
        e.insert_text('$COL<%d>' % i, e.get_position())
        e.grab_focus()

    def more():
        m = mmc.build_menu([(c.replace('_', '__'), lambda i=i: insert(i), True) for i, c in enumerate(cols)])
        m.attach_to_widget(p.w[4080], None)
        popup_at(m, p.w[4080], Gdk.Gravity.NORTH_EAST, Gdk.Gravity.NORTH_WEST, None)
    p.w[4080].add(arrow()) if p.w[4080].get_child() is None else p.w[4080].remove(p.w[4080].get_child()) or p.w[4080].add(arrow())
    p.click(4080, more)
    p.sensitive(4080, bool(cols))

    def program():
        import taskui
        got = taskui.browse(parent())
        if got:
            p.text(4052, taskui.as_windows(got[1]))

    def folder():
        d = Gtk.FileChooserDialog(title='Browse for Folder', transient_for=parent(), action=Gtk.FileChooserAction.SELECT_FOLDER)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, 'OK', Gtk.ResponseType.OK)
        if d.run() == Gtk.ResponseType.OK:
            p.text(4060, d.get_filename())
        d.destroy()
    p.click(4050, program)
    p.click(4051, folder)
    return lambda: {'command': p.text(4052).strip(), 'params': p.text(4053).strip(), 'dir': p.text(4060).strip(), 'run': RUN[0]}


def new_id(pads):
    return max([p['id'] for p in pads] + [0]) + 1


def tasklist(p, cid, tasks):
    """The list of tasks with their symbols"""
    tv = p.w[cid]
    for c in tv.get_columns():
        tv.remove_column(c)
    m = Gtk.ListStore(object, str, str)
    tv.set_model(m)
    tv.set_headers_visible(True)
    for i, (title, w) in enumerate((('Task', 110), ('Description', 150))):
        c = Gtk.TreeViewColumn(title)
        c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
        c.set_fixed_width(w)
        c.set_resizable(True)
        r = Gtk.CellRendererText()
        r.set_property('ellipsize', Pango.EllipsizeMode.END)
        c.pack_start(r, True)
        c.add_attribute(r, 'text', i + 1)
        tv.append_column(c)
    for t in tasks:
        m.append([t, t['name'], t.get('desc', '')])
    return tv, m


# ---------------------------------------------------------------------------------- the wizards
class Wizard(wizard97.Wizard):
    """The frame of Wizard97 with the CD's templates in it"""

    def art(self, _c=None):
        pass

    def __init__(self, con):
        self.con, self.result, self.p = con, None, {}
        super().__init__(con.top)
        self.connect('key-press-event', self._enter)

    def _enter(self, _w, ev):
        """Enter in a list presses the button with the thick frame"""
        b = self.get_default_widget()
        if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and isinstance(self.get_focus(), Gtk.TreeView) and b is not None:
            if b.get_sensitive():
                b.clicked()
            return True
        return False

    def outside(self, name, number):
        box = wizard97.PPage()
        white = Gtk.EventBox()
        white.get_style_context().add_class('w2k-white')
        white.set_size_request(wizard97.W, wizard97.H)
        box.put(white, 0, 0)
        p = w2kdlg.DlgPage('mmcndmgr', number)
        tpl.static_icons(p, bitmap('1073'))
        for c in p.get_children():
            if isinstance(c, Gtk.Image):
                c._w2k_rect = (0, 0, 164, 314)
        for cid in (4099, 4100):
            if cid in p.w:
                p.w[cid].set_markup('<span font_family="PANELESS Verdana 16,Verdana" weight="bold" size="12288">%s</span>' % GLib.markup_escape_text(p.text(cid)))
        box.put(p, 0, 0)
        self.stack.add_named(box, name)
        self.p[name] = p
        return p

    def inside(self, name, number, title, sub):
        def header(_w, cr):
            s = bitmap('230')
            if s is not None:
                cr.set_source_surface(s, 0, 0)
                cr.get_source().set_filter(cairo.FILTER_NEAREST)
                cr.paint()
            return True
        box = wizard97.Interior(title, sub, lambda cr, c: header(None, cr))
        p = w2kdlg.DlgPage('mmcndmgr', number)
        p.dh = min(p.dh, 148)                            # some templates are taller than the frame, with nothing down there
        p.set_size_request(-1, -1)
        box.put(p, 11, 71)
        self.stack.add_named(box, name)
        self.p[name] = p
        for w in p.w.values():
            if isinstance(w, Gtk.Entry):
                w.connect('changed', self.update)
                w.set_activates_default(True)
        return p

    def ask(self):
        """Runs until Finish or Cancel -> the result or None"""
        loop = GLib.MainLoop()
        self.connect('destroy', lambda *_: loop.quit())
        loop.run()
        return self.result

    def complain(self, text):
        w2kui.msgbox(self, text, 'Microsoft Management Console', 'warning')
        return None


class PadWizard(Wizard):
    title = 'New Taskpad View Wizard'

    def pages(self):
        n = self.con.node
        self.pad = {'id': new_id(self.con.frame.pads), 'name': n.title, 'desc': '', 'style': 'horizontal', 'size': 'medium', 'tips': True, 'one': False,
                    'default': True, 'path': self.con.frame.path_of(n), 'type': self.con.kind(), 'tasks': []}
        self.outside('welcome', 1083)
        self.style = style_page(self.inside('style', 1084, 'Taskpad Display', 'You can choose the way this taskpad displays the details pane of the tree item you selected.'), self.pad)
        self.target = target_page(self.inside('target', 1098, 'Taskpad Target', 'You can apply this taskpad view to more than one tree item.'), self.pad)
        p = self.inside('name', 1085, 'Name and Description', 'You can type a new name and a description for this taskpad.')
        p.text(1001, self.pad['name'])
        self.outside('finish', 1097).check(1018, True)

    def entered(self, name):
        return self.p['name'].w[1001] if name == 'name' else None

    def next_page(self, name):
        if name == 'welcome':
            return 'style'
        if name == 'style':
            self.pad['style'], self.pad['size'], self.pad['tips'] = self.style()
            return 'target'
        if name == 'target':
            self.pad.update(self.target())
            return 'name'
        if name == 'name':
            self.pad['name'], self.pad['desc'] = self.p['name'].text(1001).strip(), self.p['name'].text(4091).strip()
            return 'finish' if self.pad['name'] else self.complain('You must enter a name for the taskpad.')
        self.result = self.pad, self.p['finish'].check(1018)
        self.destroy()


class TaskWizard(Wizard):
    title = 'New Task Wizard'

    def __init__(self, con, pad):
        self.pad = pad
        super().__init__(con)

    def pages(self):
        self.task, self.made = {}, []
        self.outside('welcome', 1072)
        p = self.inside('kind', 1089, 'Command Type', 'Tasks can run command lines, launch menu command, or navigate to other tree items.')
        p.check(4115, True)
        p.sensitive(4155, bool(self.con.frame.favorites))
        self._menu_page()
        self.shell = shell_page(self.inside('shell', 1076, 'Enter Commands and Parameters', 'You can choose a command line for this task.'), {}, lambda: self, self.con)
        p = self.inside('favorite', 1099, 'Navigation Task', 'Favorites are links to tree items. You can create a task that navigates to a taskpad view for another tree item.')
        self.favs = self.con.frame.favorite_tree()
        sw = w2kui.white_scroller(self.favs)
        x, y, w, h = w2kdlg.rect(21, 33, 197, 104)
        sw._w2k_rect = x, y, w, h
        p.put(sw, x, y)
        self.favs.get_selection().connect('changed', self.update)
        p = self.inside('name', 1074, 'Name and Description', 'You can type a new name and a description for this task.')
        self.icon = icon_page(self.inside('icon', 1075, 'Task Icon', 'You can choose an icon to represent this task.'), '21')
        p = self.outside('finish', 1090)
        p.check(4124, False)

    def _menu_page(self):
        p = self.inside('menu', 1077, 'Shortcut Menu Command', "You can select a menu command from an item on the console tree or from the list in the details pane for that item.")
        con = self.con
        p.combo(4153, (['List in details pane'] if isinstance(con.view, mmc.ListView) and self.pad['style'] != 'none' else []) + ['Tree item task'], None)
        p.w[4153].set_active(0)
        # the tree of the console
        tv = p.w[4069]
        m = Gtk.TreeStore(str, str, object)
        tv.set_model(m)
        tv.set_enable_tree_lines(True)
        tv.set_level_indentation(0)

        def add(it, node):
            i = m.append(it, ['', node.title, node])
            for c in node.children():
                add(i, c)
        for r in con.roots:
            add(None, r)
        tv.expand_all()
        # the lines of the list
        lv = p.w[4110]
        if isinstance(con.view, mmc.ListView):
            for r in list(con.view.store)[:200]:
                lv.get_model().append(['', r[1], r.path])
        lv.set_headers_visible(False)
        self.lab = next((c for c in p.get_children() if isinstance(c, Gtk.Label) and c.get_text() == 'Console Tree:'), None)

        def source():
            return p.w[4153].get_active_text() == 'List in details pane'

        def fill(*_):
            lst = source()
            p.outer[4069].set_visible(not lst)
            p.outer[4110].set_visible(lst)
            p.w[4159].set_visible(not lst)
            p.w[4154].set_text(p.said if lst else '')
            mo = p.w[4067].get_model()
            mo.clear()
            if lst:
                it = lv.get_selection().get_selected()[1]
                if it is not None:
                    con.view.tv.set_cursor(lv.get_model()[it][2], None, False)
                rows = commands(con)
            else:
                it = tv.get_selection().get_selected()[1]
                self.node = m[it][2] if it is not None else con.node
                rows = commands(con, None if self.node is con.node else self.node.create_view(con.host), True)
            for n, _c, _on in rows:
                mo.append(['', n, n])
            self.update()
        p.said = p.text(4154)
        p.w[4153].connect('changed', fill)
        tv.get_selection().connect('changed', fill)
        lv.get_selection().connect('changed', fill)
        p.w[4067].get_selection().connect('changed', self.update)
        self.lines, self.source, self.fill = lv, source, fill

    def entered(self, name):
        if name == 'menu':
            if self.source() and len(self.lines.get_model()):
                self.lines.get_selection().select_path(Gtk.TreePath.new_first())
            self.fill()
            return self.lines if self.source() else self.p['menu'].w[4069]
        if name == 'name':
            p = self.p['name']
            p.text(4071, self.task.get('name', ''))
            return p.w[4071]
        if name == 'finish':
            tasklist(self.p['finish'], 4036, self.pad['tasks'] + self.made + [self.task])
        return self.p['shell'].w[4052] if name == 'shell' else None

    def picked(self):
        m, it = self.p['menu'].w[4067].get_selection().get_selected()
        return m[it][1] if it is not None else ''

    def next_page(self, name):
        p = self.p[name]
        if name == 'welcome':
            return 'kind'
        if name == 'kind':
            return 'menu' if p.check(4115) else 'shell' if p.check(4116) else 'favorite'
        if name == 'menu':
            c = self.picked()
            if not c:
                return self.complain('You must select a command.')
            self.task = {'kind': 'menu', 'source': 'list' if self.source() else 'tree', 'command': c, 'name': c.split('->')[-1],
                         'path': self.con.frame.path_of(self.con.node if self.source() else self.node)}
            return 'name'
        if name == 'shell':
            t = self.shell()
            if not t['command']:
                return self.complain('You must enter a command.')
            stem = re.split(r'[\\/]', t['command'].strip('"'))[-1]
            self.task = dict(t, kind='shell', name=os.path.splitext(stem)[0] or stem)
            return 'name'
        if name == 'favorite':
            m, it = self.favs.get_selection().get_selected()
            f = m[it][2] if it is not None else None
            if not f or 'path' not in f:
                return self.complain('You must select a valid target node.')
            self.task = {'kind': 'favorite', 'favorite': f, 'name': f['name']}
            return 'name'
        if name == 'name':
            b = p.w[4130].get_buffer()
            self.task['name'], self.task['desc'] = p.text(4071).strip(), b.get_text(*b.get_bounds(), False).strip()
            return 'icon' if self.task['name'] else self.complain('You must enter a name for the task.')
        if name == 'icon':
            self.task['symbol'] = self.icon()
            return 'finish' if self.task['symbol'] else self.complain('You must choose a symbol for the task.')
        self.made.append(self.task)
        if p.check(4124):                               # Run this wizard again
            self.task, self.history = {}, []
            p.check(4124, False)
            self.p['name'].w[4130].get_buffer().set_text('')
            self.show_page('welcome')
            return None
        self.result = self.made
        self.destroy()


# ---------------------------------------------------------------------------------- Edit Taskpad View, Modify Task
class Sheet(w2kui.PropertySheet):
    """OK and Cancel, waited for. `ok_call` keeps the sheet open when it returns nothing."""
    ok_call = None

    def __init__(self, parent, title):
        super().__init__(parent, title, apply_button=False)
        self.set_modal(True)

    def _ok(self):
        if self.ok_call():
            self.destroy()

    def wait(self):
        loop = GLib.MainLoop()
        self.connect('destroy', lambda *_: loop.quit())
        self.show_all()
        loop.run()


def edit_task(parent, con, t):
    """Modify Task: General, Command Line (only for a command line), Task Icon"""
    s = Sheet(parent, 'Modify Task')
    p = tpl.page(s, 'mmcndmgr', 1081)
    p.text(4071, t['name'])
    p.w[4130].get_buffer().set_text(t.get('desc', ''))
    shell = shell_page(tpl.page(s, 'mmcndmgr', 1080), t, lambda: s, con) if t['kind'] == 'shell' else None
    icon = icon_page(tpl.page(s, 'mmcndmgr', 1082), t.get('symbol', '21'))
    done = []

    def ok():
        b = p.w[4130].get_buffer()
        if not p.text(4071).strip():
            w2kui.msgbox(s, 'You must enter a name for the task.', 'Microsoft Management Console', 'warning')
            return False
        t['name'], t['desc'], t['symbol'] = p.text(4071).strip(), b.get_text(*b.get_bounds(), False).strip(), icon() or t.get('symbol', '21')
        if shell:
            t.update(shell())
        done.append(1)
        return True
    s.ok_call = ok
    s.wait()
    return bool(done)


def edit_pad(con, pad):
    """Edit Taskpad View: the sheet with General and Tasks -> was something changed?"""
    s = Sheet(con.top, '%s Properties' % pad['name'])
    p = tpl.page(s, 'mmcndmgr', 1057)
    p.text(1001, pad['name'])
    p.text(4091, pad.get('desc', ''))
    style, more = style_page(p, pad), {}

    def options():
        d = tpl.dlg(s, 'mmcndmgr', 1059)
        read = target_page(d.page, dict(pad, **more))
        d.show_all()
        if d.run() == tpl.OK:
            more.update(read())
        d.destroy()
    p.click(1012, options)
    q = tpl.page(s, 'mmcndmgr', 108)
    tasks = [dict(t) for t in pad['tasks']]
    tv, m = tasklist(q, 4036, tasks)

    def cur():
        it = tv.get_selection().get_selected()[1]
        return m.get_path(it)[0] if it is not None else None

    def fill(at=None):
        tasklist(q, 4036, tasks)
        nonlocal m
        m = tv.get_model()
        if tasks and at is not None:
            tv.get_selection().select_path(max(0, min(at, len(tasks) - 1)))
        state()

    def state(*_):
        i = cur()
        for c, on in ((1015, i is not None), (1017, i is not None), (1020, bool(i)), (1021, i is not None and i < len(tasks) - 1)):
            q.sensitive(c, on)

    def add():
        got = TaskWizard(con, dict(pad, tasks=tasks)).ask()
        if got:
            tasks.extend(got)
            fill(len(tasks) - 1)

    def move(step):
        i = cur()
        tasks[i], tasks[i + step] = tasks[i + step], tasks[i]
        fill(i + step)
    q.click(1014, add)
    q.click(1015, lambda: (tasks.pop(cur()), fill(0)))
    q.click(1017, lambda: edit_task(s, con, tasks[cur()]) and fill(cur()))
    q.click(1020, lambda: move(-1))
    q.click(1021, lambda: move(1))
    tv.get_selection().connect('changed', state)
    tv.connect('row-activated', lambda *_: edit_task(s, con, tasks[cur()]) and fill(cur()))
    state()
    done = []

    def ok():
        if not p.text(1001).strip():
            w2kui.msgbox(s, 'You must enter a name for the taskpad.', 'Microsoft Management Console', 'warning')
            return False
        st, size, tips = style()
        pad.update(more, name=p.text(1001).strip(), desc=p.text(4091).strip(), style=st, size=size, tips=tips, tasks=tasks)
        done.append(1)
        return True
    s.ok_call = ok
    s.wait()
    return bool(done)
