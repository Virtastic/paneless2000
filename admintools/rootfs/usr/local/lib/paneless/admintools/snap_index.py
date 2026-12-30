"""Indexing Service (ciadmin.dll): the console over plocate, whose index of all file names is what Search uses here.

One catalog, as Windows 2000 Professional has one ("System"): its folders come from /etc/updatedb.conf, its size and number of files from the
index itself, its state from the timer that renews it. The query form follows ciquery.htm of the CD; it finds names, because the index has no
words of the files. Start, Stop and Rescan ask for the password of an administrator (paneless-admintools-helper index)."""
import fnmatch
import os
import shlex
import subprocess
import sys

import gi

gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

import mmc  # noqa: E402
import privileged  # noqa: E402
import w2kui  # noqa: E402

TITLE, DB, CONF, TIMER = 'Indexing Service', '/var/lib/plocate/plocate.db', '/etc/updatedb.conf', 'plocate-updatedb.timer'
PAGE = 25                                    # as many as one page of ciquery.htm
MOST = 5000


def shellns():
    if '/usr/lib/paneless-explorer' not in sys.path:
        sys.path.append('/usr/lib/paneless-explorer')
    import shellns as m
    return m


def win(path):
    return shellns().win_path(GLib.filename_to_uri(path, None), full=True) or path


def active(unit):
    return subprocess.run(['systemctl', 'is-active', unit], stdout=subprocess.PIPE, text=True).stdout.strip() in ('active', 'activating', 'reloading')


def state():
    """(is it there, is it on, is it reading the disk)"""
    if not os.path.exists('/usr/bin/plocate'):
        return False, False, False
    return True, active(TIMER), active('plocate-updatedb.service')


def catalog():
    here, on, busy = state()
    size = docs = ''
    if os.path.exists(DB):
        size = '%d' % max(1, round(os.stat(DB).st_size / 1048576))
        p = subprocess.run(['plocate', '-c', '/'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        docs = w2kui.fmt_int(int(p.stdout)) if p.stdout.strip().isdigit() else ''
    return here, on, busy, size, docs


def folders():
    """[(folder, is it in the index)] from updatedb.conf"""
    out = [('/', True)]
    try:
        with open(CONF, encoding='utf-8') as f:
            for ln in f:
                k, _, v = ln.strip().partition('=')
                if k.strip() == 'PRUNEPATHS':
                    out += [(p, False) for w in shlex.split(v) for p in w.split() if os.path.isdir(p)]
    except (OSError, ValueError):
        pass
    return out


class Control:
    """Start, Stop and Rescan: the same three for the service and its catalog"""

    def ask_start(self):
        if subprocess.run(['systemctl', '-q', 'is-enabled', 'plocate-updatedb.timer'], check=False).returncode == 0:
            return self.go('start')                          # it starts with the computer already: nothing to ask
        r = w2kui.msgbox(self.win, 'Would you like the Indexing Service to start automatically whenever you start the computer?', 'Enable Indexing?', 'question',
                         ('Yes', 'No', 'Cancel'))
        if r in (0, 1):
            self.go('start-always' if r == 0 else 'start')

    def rescan(self):
        if w2kui.msgbox(self.win, 'Initiate a full rescan of C:\\?', 'Full rescan?', 'question', ('Yes', 'No')) == 0:
            self.go('rescan')

    def go(self, what):
        w2kui.bg(privileged.run, self.went, 'index', what)
        if what == 'rescan':
            GLib.timeout_add_seconds(2, lambda: self.widget.get_mapped() and self.refresh() and False)

    def went(self, res):
        ok, err = res if isinstance(res, tuple) else (False, str(res))
        if err:
            w2kui.msgbox(self.win, err, TITLE, 'error')
        self.refresh()

    def control_items(self):
        here, on, busy = self.now
        return [('_Start', self.ask_start, here and not on), ('St_op', lambda: self.go('stop'), on), ('Pa_use', None, False)]


class CatalogsView(mmc.ListView, Control):
    can_refresh = True

    def __init__(self, window, node):
        super().__init__(window, node, [('Catalog', 90), ('Location', 150), ('Size (Mb)', 60, 'num'), ('Total Docs', 70, 'num'), ('Docs to Index', 80, 'num'),
                                        ('Word Lists', 65, 'num'), ('Saved Indexes', 85, 'num'), ('Status', 110)])
        self.now = state()
        self.refresh()

    def refresh(self):
        w2kui.bg(catalog, self.filled)

    def filled(self, r):
        if isinstance(r, Exception):
            return
        here, on, busy, size, docs = r
        self.now = here, on, busy
        self.set_rows([('folder', ['System', win(os.path.dirname(DB)), size, docs, '', '0', '1' if size else '0',
                                   'Scanning' if busy else 'Started' if on else 'Stopped'], self.node.children()[0])] if here else [])
        self.win.update_ui()

    def activate(self, payload):
        self.win.select_node(payload)

    def actions(self):
        items = self.control_items()
        if self.selected() is not None:
            items = [('_Rescan (Full)', self.rescan, not self.now[2]), mmc.SEP] + items
        return items

    def description(self):
        return 'Indexing Service on Local Machine'


class CatalogView(mmc.ChildrenView, Control):
    can_refresh = True

    def __init__(self, window, node):
        super().__init__(window, node)
        self.now = state()

    def refresh(self):
        self.now = state()
        self.win.update_ui()

    def actions(self):
        return [('_Rescan (Full)', self.rescan, self.now[0] and not self.now[2])]


class DirectoriesView(mmc.ListView, Control):
    can_refresh = True

    def __init__(self, window, node):
        super().__init__(window, node, [('Directory', 260), ('Alias', 120), ('Include in Catalog', 110)])
        self.now = state()
        self.refresh()

    def refresh(self):
        self.now = state()
        self.set_rows([('folder', [win(p), '', 'Yes' if yes else 'No'], p) for p, yes in folders()])

    def activate(self, path):
        subprocess.Popen(['paneless-explorer', path], start_new_session=True)

    def actions(self):
        return [('_New', [('_Directory', None, False)], True), ('_Rescan (Full)', self.rescan, self.now[0] and not self.now[2])]


# ------------------------------------------------------------------------------- the query form
def find(words, advanced):
    """The files the index knows by these names, with size and date; what is gone meanwhile is left out"""
    try:
        pats = shlex.split(words)
    except ValueError:
        pats = words.split()
    if not pats:
        return []
    p = subprocess.run(['plocate', '-0', '-i', '-b', '-l', str(MOST)] + ([] if advanced else ['-N']) + ['--'] + pats, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    out = []
    for raw in p.stdout.split(b'\0'):
        path = os.fsdecode(raw)
        try:
            st = os.lstat(path) if path else None
        except OSError:
            st = None
        if st is not None:
            name, low = os.path.basename(path), pats[0].lower()
            stem = os.path.splitext(name.lower())[0]
            rank = 3 if low in (stem, name.lower()) else 2 if name.lower().startswith(low) or advanced and fnmatch.fnmatch(name.lower(), low) else 1
            out.append((rank, name, path, st.st_size, st.st_mtime))
    return out


class QueryView(mmc.ResultView):
    """Query the Catalog"""

    def __init__(self, window, node):
        super().__init__(window, node)
        self.hits, self.first, self.job = [], 0, 0
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin=12)
        head = Gtk.Label()
        head.set_markup('<span font="Liberation Serif bold 18" foreground="#0000ff">Indexing Service Query Form</span>')
        page.pack_start(head, False, False, 0)
        form = Gtk.Grid(row_spacing=4, column_spacing=6, margin=8)
        self.head = Gtk.Label(xalign=0)
        form.attach(self.head, 0, 0, 2, 1)
        self.entry = Gtk.Entry(width_chars=46, max_length=100)
        self.entry.connect('activate', lambda *_: self.search())
        self.head.set_mnemonic_widget(self.entry)
        form.attach(self.entry, 0, 1, 1, 1)
        self.b_go = w2kui.button('Search', self.search, width=60)
        self.b_go.set_halign(Gtk.Align.START)
        form.attach(self.b_go, 1, 1, 1, 1)
        self.std = Gtk.RadioButton.new_with_label(None, 'Standard query (free text)')
        self.adv = Gtk.RadioButton.new_with_label_from_widget(self.std, 'Advanced query')
        self.std.connect('toggled', lambda *_: self.kind())
        form.attach(self.std, 0, 2, 2, 1)
        form.attach(self.adv, 0, 3, 1, 1)
        form.attach(self.link('Tips for searching', self.tips), 1, 3, 1, 1)
        row = Gtk.Box(spacing=6)
        self.sort, self.order = w2kui.combo(), w2kui.combo()
        for c, names in ((self.sort, ('Rank', 'Title', 'Path', 'Size', 'Modified')), (self.order, ('Descending', 'Ascending'))):
            for t in names:
                c.append_text(t)
            c.set_active(0)
            c.connect('changed', lambda *_: self.sorted())
        for t, c in (('Sort by: ', self.sort), ('Order by: ', self.order)):
            lab = Gtk.Label()
            lab.set_markup('<b>%s</b>' % t)
            row.pack_start(lab, False, False, 0)
            row.pack_start(c, False, False, 0)
        form.attach(row, 0, 4, 2, 1)
        box = Gtk.EventBox(halign=Gtk.Align.CENTER)
        frame = Gtk.Frame(shadow_type=Gtk.ShadowType.OUT)
        frame.add(form)
        box.add(frame)
        page.pack_start(Gtk.Separator(), False, False, 0)
        nav = Gtk.Box(spacing=6)
        self.count = Gtk.Label(xalign=0)
        nav.pack_start(self.count, True, True, 0)
        self.b_prev, self.b_next = w2kui.button('Previous', lambda: self.turn(-PAGE)), w2kui.button('Next', lambda: self.turn(PAGE))
        nav.pack_start(self.b_prev, False, False, 0)
        nav.pack_start(self.b_next, False, False, 0)
        page.pack_start(nav, False, False, 0)
        self.table = Gtk.Grid(row_spacing=1, column_spacing=1)
        page.pack_start(self.table, False, False, 0)
        css = Gtk.CssProvider()
        css.load_from_data(b'.q { background: #ffffcc; } .h { background: #99cccc; font-weight: bold; } label.c { padding: 1px 4px; } frame.q > border { border: 3px outset #d4d0c8; } label.s { font-family: "Liberation Serif"; font-size: 12pt; } .p { background: white; }')
        self.css = css
        page.pack_start(box, False, False, 0)
        page.reorder_child(box, 1)
        self.style(box, 'q')
        self.style(frame, 'q')
        self.style(form, 'q')

        def serif(w):                                        # the page has no font of its own: Times, as Internet Explorer shows it
            if isinstance(w, Gtk.Label) and w is not head:
                self.style(w, 's')
            elif isinstance(w, Gtk.Container) and not isinstance(w, Gtk.ComboBox) and type(w) is not Gtk.Button:
                w.foreach(serif)
        serif(page)
        ev = Gtk.EventBox()
        self.style(ev, 'p')
        ev.add(page)
        self.widget = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
        self.widget.add(ev)
        self.kind()
        self.widget.connect('map', lambda *_: self.widget.show_all() or self.show())

    def style(self, w, name):
        w.get_style_context().add_provider(self.css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 5)
        w.get_style_context().add_class(name)
        return w

    def link(self, text, cb, line=False):
        lab = Gtk.Label(xalign=0 if line else 1)
        lab.set_markup('<a href="x"><span foreground="#0000ff">%s</span></a>' % GLib.markup_escape_text(text))
        lab.set_track_visited_links(False)
        lab.connect('activate-link', lambda *_: cb() or True)
        if line:
            lab.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        return lab

    def tips(self):
        subprocess.Popen(['paneless-help', 'indexing.htm'], start_new_session=True)

    def kind(self):
        self.head.set_markup('<b>Enter your %s query below:</b>' % ('free text' if self.std.get_active() else 'advanced'))

    def search(self):
        t = self.entry.get_text().strip()
        if not t:
            return
        self.job += 1
        job = self.job
        self.count.set_markup('<i>Issuing query...</i>')
        self.b_go.set_sensitive(False)

        def done(r):
            if job == self.job:
                self.b_go.set_sensitive(True)
                self.hits = [] if isinstance(r, Exception) else r
                self.sorted()
        w2kui.bg(find, done, t, self.adv.get_active())

    def sorted(self):
        k = self.sort.get_active()
        self.hits.sort(key=lambda h: h[1].lower())
        self.hits.sort(key=lambda h: (h[0], h[1].lower(), h[2].lower(), h[3], h[4])[k], reverse=self.order.get_active() == 0)
        self.first = 0
        if self.job:
            self.show()

    def turn(self, n):
        self.first += n
        self.show()
        self.widget.get_vadjustment().set_value(0)

    def show(self):
        for w in self.table.get_children():
            w.destroy()
        n = len(self.hits)
        for b, on in ((self.b_prev, self.first > 0), (self.b_next, self.first + PAGE < n)):
            b.set_visible(n > 0)
            b.set_sensitive(on)
        self.table.set_visible(n > 0)
        if not n:
            self.count.set_markup('<i>No results</i>' if self.job else '')
            return
        last = min(n, self.first + PAGE)
        self.count.set_markup('<i>Query matched %s record(s). Now showing %d to %d.</i>' % (w2kui.fmt_int(n), self.first + 1, last))
        rows = [('#', 'Title', 'Size', 'Modified', 'Path')]
        rows += [(str(self.first + i + 1) + '.', h[1], w2kui.fmt_int(h[3]), w2kui.win_date(h[4]), h[2]) for i, h in enumerate(self.hits[self.first:last])]
        for y, r in enumerate(rows):
            for x, t in enumerate(r):
                if y and x in (1, 4):
                    lab = self.link(t if x == 1 else win(t), lambda p=r[4]: self.open(p), True)
                    lab.set_size_request(150 if x == 1 else 260, -1)
                    lab.set_hexpand(x == 4)
                else:
                    lab = Gtk.Label(label=t, xalign=1 if y and x in (0, 2, 3) else .5)
                self.style(lab, 'c')
                self.style(lab, 's')
                self.style(lab, 'q' if y else 'h')
                self.table.attach(lab, x, y, 1, 1)
        self.table.show_all()

    def open(self, path):
        """A document opens in its program; of a program only its folder does"""
        if not os.path.lexists(path):
            w2kui.msgbox(self.win, '%s\n\nThis file cannot be found.' % win(path), TITLE, 'warning')
            return
        kind = Gio.content_type_guess(path, None)[0] or ''
        if os.path.isdir(path) or os.access(path, os.X_OK) or Gio.content_type_is_a(kind, 'application/x-executable') or path.endswith('.desktop'):
            subprocess.Popen(['paneless-explorer', path if os.path.isdir(path) else os.path.dirname(path)], start_new_session=True)
            return
        try:
            Gio.AppInfo.launch_default_for_uri(GLib.filename_to_uri(path, None), Gdk.Display.get_default().get_app_launch_context())
        except GLib.Error:
            subprocess.Popen(['paneless-explorer', os.path.dirname(path)], start_new_session=True)

    def focus(self):
        self.entry.grab_focus()


def make_node():
    cat = mmc.Node('System', 'folder', view=CatalogView, children=[
        mmc.Node('Directories', 'folder', children=[], view=DirectoriesView),
        mmc.Node('Properties', 'folder', children=[], view=lambda w, n: mmc.MessageView(
            w, n, 'This catalog holds the names of files and folders. It stores no properties of documents.')),
        mmc.Node('Query the Catalog', 'folder', children=[], view=QueryView)])
    return mmc.Node(TITLE, 'indexing', children=[cat], view=CatalogsView)
