"""Data Sources (ODBC) on the pages of odbcint.dll, with the drivers' own setup windows (sqlsrv32.dll, odbcji32.dll).

Behind it is unixODBC (odbcini.py): what is made here is found by every program that uses ODBC, Windows programs through Wine as well.  Greyed is what has
nothing behind it: Visual Studio Analyzer, a trace library of one's own, performance counters, the retry wait time, and what the driver for Access databases
cannot do (it reads them only)."""
import os
import re
import sys

for _d in ('/usr/lib/paneless-explorer', '/usr/local/lib/paneless/admintools'):   # shellns (Windows' names of folders), w2klist
    if _d not in sys.path:
        sys.path.append(_d)

import odbcini as o  # noqa: E402
import w2kdlg  # noqa: E402
import w2kwait  # noqa: E402
import w2klist  # noqa: E402
from cplbase import DRY, Gtk, Gdk, GLib, Pango, SELBG, cpl, log, pick_tab, rgb, surface  # noqa: E402
from tapirules import pick, row_of  # noqa: E402
from w2kdlg import DlgPage, Etched, S, add_page, fit_sheet, mx, my  # noqa: E402

M, SQL, JET = 'odbcint', 'sqlsrv32', 'odbcji32'
HELPER = '/usr/local/libexec/paneless-odbc-helper'
RT, MT = Gtk.ResponseType, Gtk.MessageType


def T(n, *a):
    s = S(M, n).replace('\r', '')
    for v in a:
        s = re.sub('%s|%ld|%d', lambda _m: str(v), s, count=1)
    return s


def Q(n, *a):
    s = S(SQL, n)
    for v in a:
        s = re.sub("%s|%ld|%lu", lambda _m: str(v), s, count=1)
    return s


def shown(p):
    try:
        import shellns
        return shellns.to_win(p) or p
    except Exception:
        return p


def real(t):
    t = t.strip()
    if not t or t.startswith('/'):
        return t
    try:
        import shellns
        return shellns.from_win(t) or ''
    except Exception:
        return ''


class Cell(Gtk.CellRendererText):
    """A field of a report list without pictures: 14 px a line, the mark lies on the name only, as in the original"""
    __gtype_name__ = 'PanelessOdbcCell'
    first = False

    def __init__(self):
        super().__init__()
        self.set_fixed_size(-1, 14)

    def do_get_preferred_height(self, w):
        return 14, 14

    def do_get_preferred_width(self, w):
        return 20, 20

    def do_render(self, cr, w, bg, area, flags):
        lo = w.create_pango_layout(self.get_property('text') or '')
        sel = self.first and bool(flags & Gtk.CellRendererState.SELECTED)
        pad = 4 if self.first else 6
        room = bg.width - pad - 4
        if lo.get_pixel_size()[0] > room:
            lo.set_width(max(1, room) * Pango.SCALE)
            lo.set_ellipsize(Pango.EllipsizeMode.END)
        if sel:
            rgb(cr, SELBG if w.has_focus() else (212, 208, 200))
            cr.rectangle(bg.x + 2, bg.y, min(bg.width - 2, lo.get_pixel_size()[0] + 5), bg.height)
            cr.fill()
        cr.set_source_rgb(*((1, 1, 1) if sel and w.has_focus() else (0, 0, 0)))
        cr.move_to(bg.x + pad, bg.y)
        from gi.repository import PangoCairo
        PangoCairo.show_layout(cr, lo)


def table(tv, heads, rows=(), headed=True):
    for c in tv.get_columns():
        tv.remove_column(c)
    st = Gtk.ListStore(object, *[str] * len(heads))
    tv.set_model(st)
    tv.set_headers_visible(headed)
    tv.get_style_context().add_class('w2k-odbc')
    w2klist.full_height(tv.get_parent())                                 # the scroll bar begins beside the heading
    for r in rows:
        st.append(r)
    for i, (head, width) in enumerate(heads):
        t = Cell()
        t.first = i == 0
        c = Gtk.TreeViewColumn(head, t, text=i + 1)
        c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
        c.set_fixed_width(width)
        c.set_resizable(True)
        tv.append_column(c)
    c.set_expand(True)                                                   # the last one reaches to the edge
    return st


CSS = b""".w2k-odbc, .w2k-odbc:selected, .w2k-odbc:selected:focus { background-image: none; outline: none; -GtkWidget-focus-line-width: 0; -GtkWidget-focus-padding: 0; -GtkTreeView-expander-size: 8; -GtkTreeView-vertical-separator: 0; -GtkTreeView-horizontal-separator: 0; }
.w2k-odbc:selected, .w2k-odbc:selected:focus, .w2k-odbc:selected:backdrop { background-color: @theme_base_color; }
.w2k-odbc-grey text { background-color: @theme_bg_color; }"""



def yes_no(win, text, title=None, default=RT.YES, kind=MT.WARNING):
    d = Gtk.MessageDialog(transient_for=win, modal=True, message_type=kind, text=text)
    d.set_title(title or T(1314))
    d.add_button('_No', RT.NO)
    d.add_button('_Yes', RT.YES)
    d.set_default_response(default)
    r = d.run()
    d.destroy()
    return r == RT.YES


def say(win, text, title=None, kind=MT.WARNING):
    cpl.message(win, text, kind, title or T(1314))


def helper(job, win):
    """One request to the root helper; True when it is done.  A closed password question says nothing."""
    rc, err = w2kwait.ask(win, HELPER, job)
    if rc and rc not in (126, 127):
        say(win, err or T(1803), kind=MT.ERROR)
    return rc == 0


def choose(win, title, save=False, filters=(), start=None, name=None, folder=False):
    act = Gtk.FileChooserAction.SELECT_FOLDER if folder else Gtk.FileChooserAction.SAVE if save else Gtk.FileChooserAction.OPEN
    d = Gtk.FileChooserDialog(title=title, transient_for=win, modal=True, action=act)
    d.add_buttons('Cancel', RT.CANCEL, '_Save' if save else '_Open', RT.ACCEPT)
    for label, pats in filters:
        f = Gtk.FileFilter()
        f.set_name(label)
        for e in pats:
            f.add_pattern('*' if e == '*' else '*.' + ''.join('[%s%s]' % (c, c.upper()) for c in e))
        d.add_filter(f)
    if start:
        d.set_current_folder(start)
    if save and name:
        d.set_current_name(name)
    p = d.get_filename() if d.run() == RT.ACCEPT else None
    d.destroy()
    return p


def busy(win, fn, *a):
    """fn runs in a thread that touches no window; the window stays painted and shows the hourglass"""
    import threading
    loop, got = GLib.MainLoop(), []

    def work():
        try:
            got.append(fn(*a))
        except Exception as e:                                           # shown as a failed connection, never lost
            got.append({'ok': False, 'errors': [['HY000', 0, str(e)]], 'rows': []})
        GLib.idle_add(loop.quit)
    threading.Thread(target=work, daemon=True).start()
    with w2kwait.waiting(win, 'wait'):
        loop.run()
    return got[0]


def failed(res):
    """The driver's own words, in the form of the SQL Server driver's box"""
    out = []
    for st, num, text in res['errors'] or [['HY000', 0, 'General error']]:
        text = text.replace('[FreeTDS]', '[ODBC SQL Server Driver]').replace('[unixODBC]', '').replace('[Driver Manager]', '[ODBC Driver Manager] ')
        out.append(Q(40019, st, num, text).strip())
    return '\n'.join(dict.fromkeys(out))


def dialog(*a, **k):
    d = w2kdlg.dialog(*a, **k)
    d.page.show_all()
    return d


# ================================================================================================= wizards of the old kind (picture on the page itself)
class Wizard(Gtk.Dialog):
    """comctl32's frame 1020 around the wizard's pages"""

    def __init__(self, parent, title, module, ids, bitmap):
        super().__init__(title=title, transient_for=parent, modal=True)
        self.set_resizable(False)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
        self.p = {}
        for i in ids:
            p = self.p[i] = DlgPage(module, i)
            for c in p.ctrls:                                             # the picture has no number of its own
                if c.text == '#%d' % bitmap:
                    im = Gtk.Image.new_from_surface(surface('%s-%d' % (module, bitmap), 'img'))
                    im.set_halign(Gtk.Align.START)
                    im.set_valign(Gtk.Align.START)
                    Gtk.Fixed.put(p, im, 0, 0)
        first = self.p[ids[0]]
        W, H = first.dw, first.dh
        root = Gtk.Fixed()
        root.get_style_context().add_class(first.font_class)
        root.set_size_request(mx(W + 14), my(H + 43))
        area = self.get_content_area()
        area.set_border_width(0)
        area.pack_start(root, False, False, 0)
        self.stack = Gtk.Stack()
        self.stack.set_size_request(mx(W), my(H))
        root.put(self.stack, mx(7), my(7))
        for i, p in self.p.items():
            p.set_size_request(mx(W), my(H))
            self.stack.add_named(p, str(i))
        line = Etched('horz')
        line.set_size_request(mx(W), 2)
        root.put(line, mx(7), my(H + 14))
        self.back, self.next, self.cancel = (cpl.button(t, cb) for t, cb in (('< _Back', self.go_back), ('_Next >', self.go_next), ('Cancel', self.stop)))
        for b, x in ((self.back, W + 7 - 157), (self.next, W + 7 - 107), (self.cancel, W + 7 - 50)):
            b.get_style_context().add_class('paneless-cpl2-sized')
            b.set_size_request(75, 23)
            b.set_can_default(True)
            root.put(b, mx(x), my(H + 23))
        bar = self.get_action_area()
        self.connect('show', lambda *_: None if bar.get_children() else bar.hide())
        self.trail = []

    def begin(self, page):
        self.get_content_area().show_all()
        self.go(page)

    def go(self, page):
        self.page = page
        self.stack.set_visible_child_name(str(page))
        self.back.set_sensitive(bool(self.trail))
        self.next.set_label('Finish' if self.last(page) else '_Next >')
        w = self.enter(page)
        self.look()
        self.next.grab_default()
        (w or self.next).grab_focus()

    def go_next(self):
        n = self.leave(self.page)
        if n:
            self.trail.append(self.page)
            self.go(n)

    def go_back(self):
        if self.trail:
            self.go(self.trail.pop())

    def stop(self):
        self.response(RT.CANCEL)

    def look(self, *_):
        self.next.set_sensitive(bool(self.ready(self.page)))

    def last(self, page):
        return False

    def ready(self, page):
        return True


class NewSource(Wizard):
    """Create New Data Source: kind 'user', 'system' or 'file'.  -> done() is called when a source was made"""

    def __init__(self, parent, kind, done, folder=None):
        super().__init__(parent, 'Create New Data Source', M, (1536, 1600, 1632), 1538)
        self.kind, self.done, self.folder, self.extra, self.verify = kind, done, folder, {}, True
        p = self.p[1536]
        self.drivers = [d for d in o.drivers() if kind != 'system' or not d.user]         # another user cannot see this user's drivers
        table(p.w[1855], (('Name', 248), ('Version', 90)), [(None, d.name, d.version) for d in self.drivers])
        p.w[1855].get_selection().connect('changed', self.look)
        p.w[1855].connect('row-activated', lambda *_: self.next.clicked())
        p.click(1572, self.advanced)
        if kind != 'file':
            p.hide(1572)
        f = self.p[1600]
        f.click(1446, self.browse)
        f.w[1601].connect('changed', self.look)
        self.begin(1536)

    def driver(self):
        i = row_of(self.p[1536].w[1855])
        return self.drivers[i] if i is not None and i < len(self.drivers) else None

    def last(self, page):
        return page == 1632 or self.kind != 'file'

    def ready(self, page):
        if page == 1536:
            self.p[1536].sensitive(1572, self.driver() is not None)
            return self.driver() is not None
        return bool(self.p[1600].text(1601).strip()) if page == 1600 else True

    def enter(self, page):
        if page == 1536:
            tv = self.p[1536].w[1855]
            if self.driver() is None and self.drivers:
                pick(tv, 0)
            return tv
        if page == 1600:
            return self.p[1600].w[1601]
        t = T(1422, shown(self.path), self.driver().name) + T(1423) + ''.join('    %s=%s\n' % (k, v) for k, v in self.extra.items() if k.lower() not in o.SECRET)
        self.p[1632].w[1633].get_buffer().set_text(t)

    def leave(self, page):
        if page == 1536:
            if self.kind == 'file':
                return 1600
            self.finish()
            return None
        if page == 1600:
            t = self.p[1600].text(1601).strip()
            name = t if re.search(r'[\\/:]', t) else None
            path = real(t) if name else os.path.join(self.folder, t)
            if not path or not path.startswith('/') or not os.path.isdir(os.path.dirname(path)) or any(c in os.path.basename(path) for c in '*?"<>|'):
                say(self, T(1425), T(1424))
                return None
            if not path.lower().endswith('.dsn'):
                path += '.dsn'
            if os.path.exists(path) and not yes_no(self, T(1426), T(1424)):
                return None
            self.path = path
            return 1632
        self.finish()

    def browse(self):
        p = choose(self, 'Save As', True, (('ODBC File Data Sources', ('dsn',)), ('All Files', ('*',))), self.folder)
        if p:
            self.p[1600].text(1601, shown(p))

    def advanced(self):
        d = dialog(self, M, 1664)
        p = d.page
        buf = p.w[1666].get_buffer()
        buf.set_text(''.join('%s=%s\n' % kv for kv in self.extra.items()))
        p.check(1665, self.verify)
        while d.run() == RT.OK:
            keys, bad = {}, False
            for ln in buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False).splitlines():
                if not ln.strip():
                    continue
                k, eq, v = ln.partition('=')
                if k.strip().lower() == 'dsn':
                    say(d, T(1428), T(1427))
                    bad = True
                    break
                if not eq or not k.strip():
                    say(d, T(1800), T(1427))
                    bad = True
                    break
                keys[k.strip()] = v.strip()
            if not bad:
                self.extra, self.verify = keys, p.check(1665)
                break
        d.destroy()

    def finish(self):
        d = self.driver()
        if self.kind == 'file':
            keys = {'DRIVER': d.name, **self.extra}
            if d.kind in ('sqlserver', 'access', 'sqlite'):               # the driver asks for the rest, as Windows' drivers do
                got = setup(self, d, {'Driver': d.name, **self.extra}, None, False, file=True)
                if got is None:
                    return
                keys = {'DRIVER': d.name, **{k: v for k, v in got[1].items() if k != 'Driver'}}
            if self.verify:
                r = busy(self, o.attempt, as_connection(keys, d))
                if not r['ok'] and not yes_no(self, failed(r) + '\n\n' + T(1417), T(1418)):
                    return
            try:
                o.save_file(self.path, keys)
            except OSError as e:
                say(self, T(1894, shown(self.path), e.errno), kind=MT.ERROR)
                return
        else:
            if setup(self, d, {'Driver': d.name}, None, self.kind == 'system', keep=lambda w, n, k: store(w, self.kind == 'system', n, k)) is None:
                return
        self.response(RT.OK)
        self.done()


def as_connection(keys, d):
    """The keywords of a source as a connection string takes them: MDB Tools calls the file DBQ there"""
    k = {a: b for a, b in keys.items() if a.lower() != 'driver'}
    if d.kind == 'access':
        k = {('DBQ' if a.lower() == 'database' else a): b for a, b in k.items()}
    return {'Driver': d.name, **k}


def store(win, system, name, keys, old=None):
    if system:
        return helper({'do': 'save', 'name': name, 'old': old, 'keys': keys}, win)
    try:
        if DRY:
            log('would write', o.USER, name)
        else:
            o.save_user(name, keys, old)
    except OSError as e:
        say(win, '%s\n%s' % (T(1810), os.strerror(e.errno or 5)), kind=MT.ERROR)
        return False
    return True


# ================================================================================================= the drivers' setup windows
def setup(win, d, keys, name, system, file=False, keep=lambda _win, _name, _keys: True):
    """-> (name, keys) or None when it was cancelled.  keep() stores them; when it says False (the password question was closed), the window stays with
    everything in it."""
    fn = {'sqlserver': sqlserver, 'access': access, 'sqlite': sqlite}.get(d.kind, generic)
    return fn(win, d, dict(keys), name, system, file, keep)


def name_ok(win, title, name, old, system):
    if not o.valid(name):
        say(win, Q(40014) if name else Q(40009, name), title)
        return False
    if (old or '').lower() != name.lower() and name.lower() in [s[0].lower() for s in o.sources(system)]:
        return yes_no(win, Q(40013, name), title)
    return True


def put(keys, k, v):
    """a keyword set or, when empty, taken out; its old spelling is kept"""
    k = next((x for x in keys if x.lower() == k.lower()), k)
    if v:
        keys[k] = v
    else:
        keys.pop(k, None)


ACCESS_FILES = (('Access Databases (*.mdb)', ('mdb',)), ('All Files (*.*)', ('*',)))


def access(win, d, keys, name, system, file, keep):
    dlg = dialog(win, JET, 25)
    p = dlg.page
    title = dlg.get_title()
    db = [o.get(keys, 'Database') or o.get(keys, 'DBQ')]
    p.text(1015, name or '')
    p.text(1026, o.get(keys, 'Description'))
    if file:
        p.sensitive(1015, False)
        p.sensitive(1026, False)

    def show():
        p.text(1050, shown(db[0]) if db[0] else 'None')
        p.w[1050].set_tooltip_text(shown(db[0]) if db[0] else None)
    show()
    p.w[1050].set_ellipsize(3)

    def select():
        f = choose(dlg, S(JET, 44507), filters=ACCESS_FILES, start=os.path.dirname(db[0]) if db[0] else None)
        if f:
            db[0] = f
            show()
    p.click(1019, select)
    p.check(121, True)
    p.check(1018, True)                                                  # MDB Tools only reads
    for c in (122, 1018, 1017, 118, 164, 1114, 1115):
        p.sensitive(c, False)
    parts = (1078, 1114, 118, 1115, 164, 1017, 1018)                    # "Options>>" opens the lower group
    small, whole = my(176), my(p.dh)

    def fold(open_):
        for c in parts:
            p.outer[c].set_visible(open_)
        p.sensitive(134, not open_)
        p.set_size_request(mx(p.dw), whole if open_ else small)
    p.click(134, lambda: fold(True))
    fold(False)
    (p.w[1019] if file else p.w[1015]).grab_focus()
    out = None
    while dlg.run() == RT.OK:
        n = p.text(1015).strip()
        if not file and not name_ok(dlg, title, n, name, system):
            p.w[1015].grab_focus()
            continue
        if not db[0]:
            say(dlg, S(JET, 44507), title)
            p.w[1019].grab_focus()
            continue
        if not os.path.isfile(db[0]):
            say(dlg, S(JET, 44517).split('.')[0].replace('%s', shown(db[0])) + '.', title)
            continue
        keys.pop('DBQ', None)
        put(keys, 'Description', p.text(1026).strip())
        put(keys, 'Database', db[0])
        if keep(dlg, n, keys):
            out = (n, keys)
            break
    dlg.destroy()
    return out


# the setup windows of drivers that Windows 2000 did not have, in the manner of its own ones: templates of ours in dlg/odbcown
def own_dialog(win, kind, d):
    dlg = w2kdlg.dialog(win, 'odbcown', kind, title=S(JET, 44505).replace('%s', d.name.replace(' ODBC Driver', '')))
    dlg.page.show_all()
    return dlg


SQLITE_FILES = (('SQLite Databases (*.db, *.sqlite)', ('db', 'sqlite', 'sqlite3', 'db3')), ('All Files (*.*)', ('*',)))


def sqlite(win, d, keys, name, system, file, keep):
    dlg = own_dialog(win, 'sqlite', d)
    p, title = dlg.page, dlg.get_title()
    db = [o.get(keys, 'Database')]
    p.text(1015, name or '')
    p.text(1026, o.get(keys, 'Description'))
    if file:
        p.sensitive(1015, False)
        p.sensitive(1026, False)
    p.w[1050].set_ellipsize(3)

    def show():
        p.text(1050, shown(db[0]) if db[0] else 'None')
    show()

    def select():
        f = choose(dlg, S(JET, 44507), filters=SQLITE_FILES)
        if f:
            db[0] = f
            show()

    def create():
        import sqlite3
        f = choose(dlg, S(JET, 44525), True, SQLITE_FILES, name='New Database.db')
        if not f:
            return
        if os.path.exists(f):
            say(dlg, 'Cannot create a file when that file already exists.', title)
            return
        try:
            c = sqlite3.connect(f)
            c.execute('VACUUM')                                          # writes the file's first page
            c.close()
        except (sqlite3.Error, OSError) as e:
            say(dlg, str(e), title, MT.ERROR)
            return
        db[0] = f
        show()
        say(dlg, S(JET, 44511).replace('%s', shown(f)), title, MT.INFO)
    p.click(1019, select)
    p.click(1006, create)
    (p.w[1019] if file else p.w[1015]).grab_focus()
    out = None
    while dlg.run() == RT.OK:
        n = p.text(1015).strip()
        if not file and not name_ok(dlg, title, n, name, system):
            continue
        if not db[0] or not os.path.isfile(db[0]):                       # the driver would make an empty file at the first connection
            say(dlg, S(JET, 44507) if not db[0] else S(JET, 44517).split('.')[0].replace('%s', shown(db[0])) + '.', title)
            p.w[1019].grab_focus()
            continue
        put(keys, 'Description', p.text(1026).strip())
        put(keys, 'Database', db[0])
        if keep(dlg, n, keys):
            out = (n, keys)
            break
    dlg.destroy()
    return out


def generic(win, d, keys, name, system, file, keep):
    dlg = own_dialog(win, 'keys', d)
    p, title = dlg.page, dlg.get_title()
    p.text(1015, name or '')
    p.text(1026, o.get(keys, 'Description'))
    if file:
        p.sensitive(1015, False)
        p.sensitive(1026, False)
    buf = p.w[1666].get_buffer()
    buf.set_text(''.join('%s=%s\n' % (k, v) for k, v in keys.items() if k.lower() not in ('driver', 'description')))
    p.w[1666 if file else 1015].grab_focus()
    out = None
    while dlg.run() == RT.OK:
        n = p.text(1015).strip()
        if not file and not name_ok(dlg, title, n, name, system):
            continue
        new, bad = {'Driver': keys['Driver']}, False
        put(new, 'Description', p.text(1026).strip())
        for ln in buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False).splitlines():
            k, eq, v = ln.partition('=')
            if ln.strip() and (not eq or not k.strip()):
                bad = True
            elif ln.strip():
                new[k.strip()] = v.strip()
        if bad:
            say(dlg, T(1800), title)
            continue
        if keep(dlg, n, new):
            out = (n, new)
            break
    dlg.destroy()
    return out


# ------------------------------------------------------------------------------------------------- SQL Server
def report(d, cid, lines):
    """A read-only field of several lines: grey, with its scroll bar always there"""
    tv = d.page.w[cid]
    tv.get_style_context().add_class('w2k-odbc-grey')
    tv.set_cursor_visible(False)
    tv.get_parent().set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.ALWAYS)
    tv.get_buffer().set_text('\n'.join(lines))


class SqlWizard(Wizard):
    def __init__(self, win, d, keys, name, system, file, keep):
        super().__init__(win, S(SQL, 40029) if name is None else S(SQL, 40008), SQL, (31100, 31101, 31102, 31103), 30100)
        self.d, self.keys, self.old, self.system, self.file, self.keep, self.out = d, keys, name, system, file, keep, None
        a, b, c, e = (self.p[i] for i in (31100, 31101, 31102, 31103))
        a.text(30700, name or '')
        a.text(30701, o.get(keys, 'Description'))
        if file:
            a.sensitive(30700, False)
            a.sensitive(30701, False)
        srv = o.get(keys, 'Server') + (',' + o.get(keys, 'Port') if o.get(keys, 'Port') not in ('', '1433') else '')
        a.combo(30709, ['(local)'])
        a.w[30709].get_child().set_text(srv)
        trusted = o.get(keys, 'Trusted_Connection').lower() in ('yes', 'y', '1', 'true')
        b.check(30703 if trusted or name is None else 30704, True)
        for w in (30703, 30704, 30711):
            b.w[w].connect('toggled', self.mode)
        b.check(30711, True)
        b.w[30700].set_text(os.environ.get('USER', '') if name is None else o.get(keys, 'UID'))
        self.mode()
        self.server_db = self.server_lang = None
        # what FreeTDS has no switch for is greyed with the value it has
        c.w[30711].set_active(bool(o.get(keys, 'Database')))
        c.combo(30010, [])
        c.w[30010].get_child().set_text(o.get(keys, 'Database') or S(SQL, 40021))
        c.w[30711].connect('toggled', lambda *_: c.sensitive(30010, c.check(30711)))
        c.sensitive(30010, c.check(30711))
        c.w[30721].set_active(bool(o.get(keys, 'AttachDbFilename')))
        c.text(30700, o.get(keys, 'AttachDbFilename'))
        c.w[30721].connect('toggled', lambda *_: c.sensitive(30700, c.check(30721)))
        c.sensitive(30700, c.check(30721))
        c.check(30714, True)
        c.check(30715, True)
        for w in (30713, 30703, 30704, 30714, 30715, 30712):
            c.sensitive(w, False)
        e.w[30711].set_active(bool(o.get(keys, 'Language')))
        e.combo(30011, [])
        e.w[30011].get_child().set_text(o.get(keys, 'Language') or S(SQL, 40021))
        e.w[30711].connect('toggled', lambda *_: e.sensitive(30011, e.check(30711)))
        e.sensitive(30011, e.check(30711))
        e.check(30713, True)
        for w, t in ((30700, 'C:\\QUERY.LOG'), (30701, '30000'), (30702, 'C:\\STATS.LOG')):
            e.text(w, t)
        for w in (30713, 30712, 30714, 30700, 30716, 30701, 30715, 30702, 30717):
            e.sensitive(w, False)
        for w in (30700, 30701):
            a.w[w].connect('changed', self.look)
        a.w[30709].get_child().connect('changed', self.look)
        self.begin(31100)

    def last(self, page):
        return page == 31103

    def go(self, page):
        super().go(page)
        first = page == 31100
        self.back.set_label('Finish' if first else '< _Back')
        if first:
            self.look()

    def look(self, *_):
        super().look()
        if self.page == 31100:
            self.back.set_sensitive(self.next.get_sensitive())

    def go_back(self):
        if self.page != 31100:
            return super().go_back()
        if self.leave(31100):                                             # Finish: everything else as it is
            self.leave(31103)

    def mode(self, *_):
        b = self.p[31101]
        on = b.check(30711) and b.check(30704)
        for w in (30700, 30701, 30719, 30720):
            b.sensitive(w, on)

    def ready(self, page):
        a = self.p[31100]
        return page != 31100 or bool((self.file or a.text(30700).strip()) and a.w[30709].get_child().get_text().strip())

    def enter(self, page):
        if page == 31100:
            return self.p[page].w[30709].get_child() if self.file else self.p[page].w[30700]

    def collect(self, password=True):
        a, b, c, e = (self.p[i] for i in (31100, 31101, 31102, 31103))
        k = dict(self.keys)
        if not self.file:
            put(k, 'Description', a.text(30701).strip())
        srv = a.w[30709].get_child().get_text().strip()
        host, _x, port = srv.partition(',')
        host = 'localhost' if host.strip().lower() in ('(local)', '.', 'local') else host.strip()
        put(k, 'Server', host)
        put(k, 'Port', port.strip() if port.strip().isdigit() else '' if '\\' in host else '1433')       # an instance has the port its server names
        trusted = b.check(30703)
        put(k, 'Trusted_Connection', 'Yes' if trusted else '')
        put(k, 'UID', '' if trusted else b.text(30700).strip())
        k.pop('PWD', None)
        if password and not trusted:
            put(k, 'PWD', b.text(30701))
        put(k, 'Database', c.w[30010].get_child().get_text().strip() if c.check(30711) and c.w[30010].get_child().get_text() != S(SQL, 40021) else '')
        put(k, 'AttachDbFilename', c.text(30700).strip() if c.check(30721) else '')
        put(k, 'Language', e.w[30011].get_child().get_text().strip() if e.check(30711) and e.w[30011].get_child().get_text() != S(SQL, 40021) else '')
        return k

    def leave(self, page):
        if page == 31100:
            n = self.p[31100].text(30700).strip()
            if not self.file and not name_ok(self, S(SQL, 40008), n, self.old, self.system):
                self.p[31100].w[30700].grab_focus()
                return None
            return 31101
        if page == 31101:
            if self.p[31101].check(30711):
                k = {a: b for a, b in self.collect().items() if a.lower() in ('driver', 'server', 'port', 'trusted_connection', 'uid', 'pwd')}
                r = busy(self, o.attempt, k, 'SELECT name FROM master..sysdatabases ORDER BY name')
                if not r['ok']:
                    say(self, failed(r), S(SQL, 40001), MT.ERROR)
                    return None
                c, e = self.p[31102], self.p[31103]
                was = c.w[30010].get_child().get_text()
                c.combo(30010, [x[0] for x in r['rows'] if x and x[0]])
                c.w[30010].get_child().set_text(was)
                lang = busy(self, o.attempt, k, 'SELECT name FROM master..syslanguages ORDER BY name')
                was = e.w[30011].get_child().get_text()
                e.combo(30011, [x[0] for x in lang['rows'] if x and x[0]] or [S(SQL, 40021)])
                e.w[30011].get_child().set_text(was)
            return 31102
        if page == 31102:
            return 31103
        if self.summary():
            self.out = (self.p[31100].text(30700).strip(), {a: b for a, b in self.collect(False).items()})
            self.response(RT.OK)

    def summary(self):
        k = self.collect()
        a = self.p[31100]
        lines = [S(SQL, 40034).split(' Version')[0] + ' Version ' + '.'.join((self.d.version.split('.') + ['0', '0'])[:3]), '',
                 '%s: %s' % (S(SQL, 40501), a.text(30700).strip()), '%s: %s' % (S(SQL, 40503), o.get(k, 'Description')),
                 '%s: %s' % (S(SQL, 40505), a.w[30709].get_child().get_text().strip()), '%s: %s' % (S(SQL, 40510), o.get(k, 'Database') or S(SQL, 40021)),
                 '%s: %s' % (S(SQL, 40511), o.get(k, 'Language') or S(SQL, 40021)), '%s: %s' % (S(SQL, 40514), 'Yes'), '%s: %s' % (S(SQL, 40515), 'No'),
                 '%s: %s' % (S(SQL, 40518), 'No'), '%s: %s' % (S(SQL, 40520), 'Yes' if o.get(k, 'Trusted_Connection') else 'No'),
                 '%s: %s' % (S(SQL, 40521), 'No'), '%s: %s' % (S(SQL, 40522), S(SQL, 40035)), '%s: %s' % (S(SQL, 40523), 'No'), '%s: %s' % (S(SQL, 40524), 'Yes'), '%s: %s' % (S(SQL, 40525), 'Yes')]
        if self.file:
            lines = lines[:2] + lines[4:]
        dlg = dialog(self, SQL, 31105)
        report(dlg, 30700, lines)
        dlg.page.click(30716, lambda: self.test(dlg))
        dlg.page.w[30716].grab_focus()
        ok = False
        while not ok and dlg.run() == RT.OK:
            ok = self.keep(dlg, a.text(30700).strip(), self.collect(False))
        dlg.destroy()
        return ok

    def test(self, win):
        k = self.collect()
        if not o.get(k, 'Trusted_Connection') and not o.get(k, 'PWD'):
            k = login(win, k)
            if k is None:
                return
        r = busy(win, o.attempt, k, 'SELECT @@VERSION')
        t = [S(SQL, 40034).split(' Version')[0] + ' Version ' + '.'.join((self.d.version.split('.') + ['0', '0'])[:3]), '', S(SQL, 40038), '', S(SQL, 40039)]
        if r['ok']:
            t += [S(SQL, 40040), S(SQL, 40041)]
            bad = bool(r['errors'])
            if bad:
                t += [failed(r)]
            t += [S(SQL, 40042), '', S(SQL, 40044 if bad else 40043)]
        else:
            t += [failed(r), '', S(SQL, 40044)]
        d = dialog(win, SQL, 31106)
        report(d, 30700, t)
        d.page.w[1].grab_focus()
        d.run()
        d.destroy()


def login(win, keys):
    """SQL Server Login: the password for this one connection; it is not kept"""
    d = dialog(win, SQL, 31000)
    p = d.page
    for c in (30005, 30502, 30503, 30504, 30505, 30506, 30010, 30011, 30008, 30009, 30508):
        p.hide(c)
    p.sensitive(30508, True)
    p.outer[30508].set_no_show_all(False)
    p.outer[30508].show()
    p.text(30002, o.get(keys, 'Server')) if 30002 in p.w else None
    p.hide(30507)
    p.text(30006, o.get(keys, 'UID'))
    p.w[30509].connect('toggled', lambda *_: [p.sensitive(c, not p.check(30509)) for c in (30500, 30006, 30501, 30007)])
    p.set_size_request(mx(p.dw), my(84))
    p.w[30007 if p.text(30006) else 30006].grab_focus()
    out = None
    if d.run() == RT.OK:
        out = dict(keys)
        if p.check(30509):
            out['Trusted_Connection'] = 'Yes'
        else:
            put(out, 'UID', p.text(30006).strip())
            put(out, 'PWD', p.text(30007))
    d.destroy()
    return out


def sqlserver(win, d, keys, name, system, file, keep):
    w = SqlWizard(win, d, keys, name, system, file, keep)
    w.run()
    out = w.out
    w.destroy()
    return out


# ================================================================================================= the administrator
class Administrator(cpl.Sheet):
    def __init__(self, tab=None):
        prov = Gtk.CssProvider()
        prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
        super().__init__(T(1676), 'paneless-odbcad', apply_cb=self.store)
        self.set_type_hint(Gdk.WindowTypeHint.NORMAL)                     # its caption has the picture
        names = T(1675).split('|')
        self.pages = [add_page(self, DlgPage(M, i), n) for i, n in zip((1840, 1842, 1841, 1843, 1844, 1294, 1845), names)]
        self.known = o.drivers()
        self.dsn = {}
        heads = T(1677).split('|')
        for system in (False, True):
            p = self.pages[system]
            tv = p.w[1872]
            table(tv, ((heads[0], 95), (heads[1], 200)))
            tv.get_selection().connect('changed', lambda _s, s=system: self.look(s))
            tv.connect('row-activated', lambda *_, s=system: self.configure(s))
            p.click(1840, lambda s=system: self.new('system' if s else 'user'))
            p.click(1870, lambda s=system: self.drop(s))
            p.click(1881, lambda s=system: self.configure(s))
            self.fill(system)
        self.file_page()
        self.driver_page()
        self.trace_page()
        self.pool_page()
        self.about_page()
        fit_sheet(self)
        h = cpl.button('Help', lambda: cpl.spawn(['paneless-help', 'odbc.htm']))
        h.set_size_request(75, 24)
        h.get_style_context().add_class('paneless-cpl2-sized')
        self.apply.get_parent().pack_start(h, False, False, 0)
        self.show_all()
        self.apply.set_sensitive(False)
        pick_tab(self, tab)

    # ------------------------------------------------------------------ User DSN, System DSN
    def fill(self, system, choose_=None):
        self.dsn[system] = o.sources(system)
        tv = self.pages[system].w[1872]
        st = tv.get_model()
        st.clear()
        for n, drv, _k in self.dsn[system]:
            d = o.driver_named(drv, self.known)
            st.append((None, n, d.name if d else os.path.basename(drv)))
        i = next((i for i, s in enumerate(self.dsn[system]) if s[0] == choose_), 0)
        pick(tv, i)
        self.look(system)
        if len(self.dsn) == 2:
            o.tell_wine()

    def look(self, system):
        on = row_of(self.pages[system].w[1872]) is not None and bool(self.dsn[system])
        for c in (1870, 1881):
            self.pages[system].sensitive(c, on)

    def new(self, kind):
        w = NewSource(self, kind, lambda: None, getattr(self, 'folder', None))
        r = w.run()
        w.destroy()
        if r == RT.OK:
            if kind == 'file':
                self.fill_files()
            else:
                self.fill(kind == 'system')

    def chosen(self, system):
        i = row_of(self.pages[system].w[1872])
        return self.dsn[system][i] if i is not None and i < len(self.dsn[system]) else None

    def drop(self, system):
        s = self.chosen(system)
        if s and yes_no(self, T(1315, s[0]), kind=MT.QUESTION):
            if system:
                if not helper({'do': 'remove', 'name': s[0]}, self):
                    return
            else:
                try:
                    o.remove_user(s[0])
                except OSError as e:
                    say(self, '%s\n%s' % (T(1812), os.strerror(e.errno or 5)), kind=MT.ERROR)
                    return
            self.fill(system)

    def configure(self, system):
        s = self.chosen(system)
        if not s:
            return
        d = o.driver_named(s[1], self.known)
        if d is None:
            say(self, T(1323, os.path.basename(s[1])), kind=MT.ERROR)
            return
        got = setup(self, d, {**{k: v for k, v in s[2].items() if k.lower() != 'driver'}, 'Driver': d.name}, s[0], system,
                    keep=lambda w, n, k: store(w, system, n, k, s[0]))
        if got:
            self.fill(system, got[0])

    # ------------------------------------------------------------------ File DSN
    def file_page(self):
        p = self.pages[2]
        self.folder = o.default_folder()
        tv = p.w[1884]
        table(tv, (('Name', 280),), headed=False)
        tv.get_selection().connect('changed', self.look_file)
        tv.connect('row-activated', lambda *_: self.open_file())
        p.click(1889, self.up)
        p.click(1852, lambda: self.new('file'))
        p.click(1853, self.drop_file)
        p.click(1890, self.configure_file)
        p.click(1888, self.set_directory)
        up = p.w[1889]
        up.remove(up.get_child())
        up.add(Gtk.Image.new_from_surface(surface('odbcint-1539', 'img')))
        up.set_tooltip_text('Up One Level')
        self.combo_busy = False
        p.w[1887].connect('changed', self.place)
        self.fill_files()

    def fill_files(self, choose_=None):
        p = self.pages[2]
        f = self.folder
        self.combo_busy = True
        up, d = [], f                                                    # the folder and those above it, as in an Open box
        while True:
            up.insert(0, d)
            if d == '/' or shown(d).rstrip('\\')[1:] == ':':
                break
            d = os.path.dirname(d)
        self.up_list = up
        p.combo(1887, [(x, os.path.basename(shown(x).replace('\\', '/').rstrip('/')) or shown(x)) for x in up], f)
        self.combo_busy = False
        try:
            all_ = sorted(os.listdir(f), key=str.lower)
        except OSError:
            all_ = []
        dirs = [n for n in all_ if not n.startswith('.') and os.path.isdir(os.path.join(f, n))]
        files = [n for n in all_ if n.lower().endswith('.dsn') and os.path.isfile(os.path.join(f, n))]
        self.files = [(n, True) for n in dirs] + [(n, False) for n in files]
        st = p.w[1884].get_model()
        st.clear()
        for n, is_dir in self.files:
            st.append((None, '[%s]' % n if is_dir else n))
        if self.files:
            pick(p.w[1884], next((i for i, x in enumerate(self.files) if x[0] == choose_), 0))
        p.sensitive(1889, len(up) > 1)
        self.look_file()

    def look_file(self, *_):
        i = row_of(self.pages[2].w[1884])
        on = i is not None and i < len(self.files) and not self.files[i][1]
        for c in (1853, 1890):
            self.pages[2].sensitive(c, on)

    def place(self, cb):
        if not self.combo_busy and cb.get_active_id() and cb.get_active_id() != self.folder:
            self.folder = cb.get_active_id()
            GLib.idle_add(lambda: self.fill_files() and False)

    def up(self):
        if len(self.up_list) > 1:
            was, self.folder = os.path.basename(self.folder), self.up_list[-2]
            self.fill_files(was)

    def open_file(self):
        i = row_of(self.pages[2].w[1884])
        if i is None:
            return
        n, is_dir = self.files[i]
        if is_dir:
            self.folder = os.path.join(self.folder, n)
            self.fill_files()
        else:
            self.configure_file()

    def drop_file(self):
        n = self.files[row_of(self.pages[2].w[1884])][0]
        if yes_no(self, T(1315, n), kind=MT.QUESTION):
            try:
                os.unlink(os.path.join(self.folder, n))
            except OSError as e:
                say(self, T(1434, n, e.errno), kind=MT.ERROR)
            self.fill_files()

    def configure_file(self):
        path = os.path.join(self.folder, self.files[row_of(self.pages[2].w[1884])][0])
        keys = o.read_file(path)
        if keys is None:
            say(self, T(1681, shown(path)), kind=MT.ERROR)
            return
        if o.get(keys, 'DSN') and not o.get(keys, 'Driver'):              # a file that only names a source of this computer
            n = o.get(keys, 'DSN')
            if n.lower() not in [s[0].lower() for x in (False, True) for s in self.dsn[x]]:
                say(self, T(1907, n, os.path.basename(path)))
            return
        d = o.driver_named(o.get(keys, 'Driver'), self.known)
        if d is None:
            say(self, T(1323, o.get(keys, 'Driver')), kind=MT.ERROR)
            return
        got = setup(self, d, {'Driver': d.name, **{k: v for k, v in keys.items() if k.lower() != 'driver'}}, None, False, file=True)
        if got:
            try:
                o.save_file(path, {'DRIVER': d.name, **{k: v for k, v in got[1].items() if k != 'Driver'}})
            except OSError as e:
                say(self, T(1894, shown(path), e.errno), kind=MT.ERROR)

    def set_directory(self):
        if yes_no(self, T(1679, shown(self.folder)), kind=MT.QUESTION):
            try:
                o.set_default_folder(self.folder)
            except OSError:
                say(self, T(1680), kind=MT.ERROR)

    # ------------------------------------------------------------------ Drivers
    def driver_page(self):
        p = self.pages[3]
        h = T(1678).split('|')
        table(p.w[1855], ((h[0], 160), (h[1], 70), (h[2], 90), (h[3], 110), (h[4], 70)),
              [(None, d.name, d.version, d.company, d.base.upper(), d.date) for d in self.known])
        if self.known:
            pick(p.w[1855], 0)

    # ------------------------------------------------------------------ Tracing
    def trace_page(self):
        p = self.pages[4]
        self.trace, path = o.tracing()
        self.trace_file = path or os.path.join(o.HOME, 'SQL.LOG')
        p.text(1862, shown(self.trace_file))
        p.text(1865, 'C:\\WINNT\\System32\\odbctrac.dll')
        p.sensitive(1865, False)
        p.text(1882, '')
        p.w[1882].set_label(w2kdlg.mnemonic(T(1682)))
        p.w[1882].set_use_underline(True)
        p.w[1895].set_use_underline(True)
        self.trace_words()
        p.click(1895, self.trace_switch)
        p.click(1863, self.trace_browse)
        p.w[1862].connect('changed', lambda *_: self.apply.set_sensitive(True))

    def trace_words(self):
        self.pages[4].w[1895].set_label(w2kdlg.mnemonic(T(1685 if self.trace else 1684)))

    def trace_path(self):
        p = real(self.pages[4].text(1862))
        return p if p.startswith('/') and os.path.isdir(os.path.dirname(p)) and not os.path.isdir(p) else None

    def trace_set(self, on):
        path = self.trace_path()
        if path is None:
            say(self, T(1807, self.pages[4].text(1862), 3).strip(), kind=MT.ERROR)
            self.pages[4].w[1862].grab_focus()
            return False
        try:
            o.set_tracing(on, path)
        except OSError as e:
            say(self, T(1807, shown(path), e.errno).strip(), kind=MT.ERROR)
            return False
        self.trace, self.trace_file = on, path
        return True

    def trace_switch(self):
        if self.trace_set(not self.trace):
            self.trace_words()
            if self.trace:
                say(self, T(1353))

    def trace_browse(self):
        cur = self.trace_path()
        p = choose(self, T(1354), True, (('Trace Files(*.log)', ('log',)), ('All Files(*.*)', ('*',))), os.path.dirname(cur) if cur else o.HOME,
                   os.path.basename(cur) if cur else 'SQL.LOG')
        if p:
            self.pages[4].text(1862, shown(p))

    # ------------------------------------------------------------------ Connection Pooling
    def pool_page(self):
        p = self.pages[5]
        h = T(1908).split('|')
        self.shared = [d for d in self.known if not d.user]
        self.pool = {d.name: o.pooling(d) for d in self.shared}
        self.pool_new = dict(self.pool)
        tv = p.w[1440]
        table(tv, ((h[0], 180), (h[1], 88)))
        tv.connect('row-activated', lambda *_: self.pool_edit())
        self.pool_fill()
        p.check(1444, True)
        for c in (1443, 1444, 1447, 1445):
            p.sensitive(c, False)
        p.text(1445, '')

    def pool_fill(self):
        tv = self.pages[5].w[1440]
        i = row_of(tv) or 0
        st = tv.get_model()
        st.clear()
        for d in self.shared:
            n = self.pool_new[d.name]
            st.append((None, d.name, str(n) if n else T(1909)))
        if self.shared:
            pick(tv, i)

    def pool_edit(self):
        i = row_of(self.pages[5].w[1440])
        if i is None:
            return
        n = self.shared[i].name
        d = dialog(self, M, 8808)
        p = d.page
        p.text(8812, n)
        sec = self.pool_new[n]
        p.check(8810 if sec else 8809, True)
        p.text(8811, str(sec or 60))

        def look(*_):
            for c in (8814, 8811, 8815):
                p.sensitive(c, p.check(8810))
        p.w[8810].connect('toggled', look)
        look()
        p.w[8810 if sec else 8809].grab_focus()
        while d.run() == RT.OK:
            t = p.text(8811).strip()
            if p.check(8810) and not (re.fullmatch(r'\d{1,5}', t) and 0 < int(t) <= 86400):
                say(d, T(1435))
                p.w[8811].grab_focus()
                continue
            self.pool_new[n] = int(t) if p.check(8810) else 0
            self.pool_fill()
            if self.pool_new != self.pool:
                self.apply.set_sensitive(True)
            break
        d.destroy()

    # ------------------------------------------------------------------ About
    def about_page(self):
        p = self.pages[6]
        h = T(1898).split('|')
        rows = []
        for title, name in ((T(1899), 'libodbc.so.2'), (T(1840), 'libodbcinst.so.2'), (T(1903), 'libodbccr.so.2')):
            f = o.library(name)
            if f:
                rows.append((None, title, o.package_version(f) or T(1318), name.upper()))
        table(p.w[1897], ((h[0], 170), (h[1], 90), (h[2], 130)), rows)
        if rows:
            pick(p.w[1897], 0)

    # ------------------------------------------------------------------ OK and Apply
    def on_apply(self):
        if self.store():                                                  # a closed password question loses nothing
            self.apply.set_sensitive(False)
            return True
        return False

    def on_ok(self):
        if not self.apply.get_sensitive() or self.on_apply():
            self.destroy()

    def store(self):
        new = self.trace_path()
        if shown(self.trace_file) != self.pages[4].text(1862).strip() or new is None:
            if not self.trace_set(self.trace):
                return False
        diff = {k: v for k, v in self.pool_new.items() if v != self.pool[k]}
        if diff:
            if not helper({'do': 'pool', 'timeouts': diff}, self):
                return False
            self.pool = dict(self.pool_new)
        return True
