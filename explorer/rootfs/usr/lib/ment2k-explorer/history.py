# The History bar of Windows 2000's Explorer: Today, the days of this week, Last Week, 2 Weeks Ago...
#
# Two real sources, both only read: the pages Internet Explorer remembers (its history file is copied to a private folder and
# read there, since the browser keeps it locked) and the files opened on this computer (the list behind Start > Documents),
# which Windows shows under "My Computer". Nothing of its own is written down.
import configparser, datetime, os, shutil, sqlite3, tempfile, threading, time
from urllib.parse import urlsplit, unquote
import ment2k_region as region
from gi.repository import Gtk, Gdk, GLib, GObject, Gio, Pango
from ment2k_menu import popup_at

import shellns as ns
import w2kdraw as D
from chrome import TbButton
from views import FolderTree, TreeNode, ROW_H, _focus_rect

DAYS_KEPT = 20                       # Internet Options: "Days to keep pages in history"
BY_DATE, BY_SITE, BY_VISITS, BY_TODAY = 'date', 'site', 'visits', 'today'
VIEWS = (('By _Date', BY_DATE), ('By S_ite', BY_SITE), ('By _Most Visited', BY_VISITS), ('By _Order Visited Today', BY_TODAY))
COMPUTER = 'My Computer'


def browser_profile():
    """The browser's own folder, or None before its first start."""
    home = os.path.expanduser('~')
    for base in (os.path.join(os.environ.get('XDG_CONFIG_HOME') or home + '/.config', 'mozilla/firefox'),
                 os.path.join(home, '.mozilla/firefox')):
        ini = configparser.RawConfigParser(strict=False)
        try:
            ini.read(os.path.join(base, 'profiles.ini'), encoding='utf-8')
        except (configparser.Error, OSError, UnicodeDecodeError):
            continue
        inst = [ini.get(s, 'Default') for s in ini.sections() if s.startswith('Install') and ini.has_option(s, 'Default')]
        old = [ini.get(s, 'Path') for s in ini.sections() if s.startswith('Profile') and ini.has_option(s, 'Path')
               and ini.get(s, 'Default', fallback='') == '1']
        for p in inst + old:
            d = p if os.path.isabs(p) else os.path.join(base, p)
            if os.path.isfile(os.path.join(d, 'places.sqlite')):
                return d
    return None


def read_pages(since):
    """[(time, group, title, address)] of the web pages visited since then."""
    prof = browser_profile()
    if not prof:
        return []
    run = os.environ.get('XDG_RUNTIME_DIR')
    out = []
    try:
        with tempfile.TemporaryDirectory(prefix='hist-', dir=run if run and os.path.isdir(run) else None) as tmp:
            for f in ('places.sqlite', 'places.sqlite-wal'):
                if os.path.exists(os.path.join(prof, f)):
                    shutil.copyfile(os.path.join(prof, f), os.path.join(tmp, f))
            db = sqlite3.connect(os.path.join(tmp, 'places.sqlite'))
            try:
                rows = db.execute('SELECT v.visit_date, p.url, p.title FROM moz_historyvisits v JOIN moz_places p ON p.id = v.place_id '
                                  'WHERE v.visit_date >= ? AND p.hidden = 0 ORDER BY v.visit_date DESC LIMIT 5000',
                                  (int(since * 1000000),)).fetchall()
            finally:
                db.close()
    except (OSError, sqlite3.Error):
        return []
    for when, url, title in rows:
        try:
            u = urlsplit(url)
            host = u.hostname or ''
        except ValueError:
            continue
        if u.scheme in ('http', 'https', 'ftp') and host:
            short = host[4:] if host.startswith('www.') else host
            short = short.rsplit('.', 1)[0] if '.' in short and not short.replace('.', '').isdigit() else short
            out.append((when / 1000000, '%s (%s)' % (short, host), title or unquote(u.path.rstrip('/').rsplit('/', 1)[-1]) or host, url))
        elif u.scheme == 'file':
            out.append((when / 1000000, COMPUTER, title or os.path.basename(unquote(u.path)), url))
    return out


def read_files(since):
    """The same for the files opened on this computer. GTK: main thread only."""
    out = []
    for i in Gtk.RecentManager.get_default().get_items():
        if i.is_local() and i.get_visited() >= since and not i.get_private_hint() and i.exists():
            out.append((i.get_visited(), COMPUTER, ns.display_name(i.get_uri()), i.get_uri()))
    return out


def day_groups(visits, today):
    """[(name, tip, visits)], the oldest first and Today last, as Windows lists them. Weeks begin on Monday."""
    monday = today - datetime.timedelta(days=today.weekday())
    names = {}
    for v in visits:
        d = datetime.date.fromtimestamp(v[0])
        if d >= today:
            key = (0, 0)
        elif d >= monday:
            key = (0, (today - d).days)
        else:
            key = (((monday - d).days - 1) // 7 + 1, 0)
        names.setdefault(key, []).append(v)
    names.setdefault((0, 0), [])
    out = []
    for week, back in sorted(names, key=lambda k: (-k[0], -k[1])):
        if week:
            start = monday - datetime.timedelta(days=7 * week)
            name = 'Last Week' if week == 1 else '%d Weeks Ago' % week
            tip = 'Pages visited in week starting ' + region.short_date(start)
        elif back:
            d = today - datetime.timedelta(days=back)
            name, tip = region.picture('dddd', d), 'Pages visited ' + region.short_date(d)
        else:
            name, tip = 'Today', 'Pages visited Today'
        out.append((name, tip, names[(week, back)]))
    return out


class HistoryTree(FolderTree):
    """The list: calendar pages, sites, pages. No lines and no boxes; one click opens a page or unfolds a group."""
    __gsignals__ = {'open-item': (GObject.SignalFlags.RUN_FIRST, None, (str,))}
    INDENT = 16

    def __init__(self):
        self.mode = BY_DATE
        self.visits = []
        self.find = ''
        self.tips = {}
        self._run = 0
        self._open = {('Today',)}           # unfolded groups, kept when the list is read again
        super().__init__()
        self.set_has_tooltip(True)
        self.connect('query-tooltip', self._tip)

    # ---- what is in it
    def _load(self, node):
        node.loaded = True
        if node is not self.root:
            return
        node.children = []
        self.tips = {}
        if self.find:
            seen = set()
            for x in self.visits:
                if x[3] not in seen and (self.find in x[2].casefold() or self.find in unquote(x[3]).casefold()):
                    seen.add(x[3])
                    self._page(node, x)
        elif self.mode == BY_DATE:
            for name, tip, visits in day_groups(self.visits, datetime.date.today()):
                day = self._add(node, name, 'ment2k-history-day', tip=tip)
                self._sites(day, visits)
        elif self.mode == BY_SITE:
            self._sites(node, self.visits)
        else:
            v = self.visits
            if self.mode == BY_TODAY:
                v = [x for x in v if datetime.date.fromtimestamp(x[0]) >= datetime.date.today()]
            count = {}
            for x in v:
                count[x[3]] = count.get(x[3], 0) + 1
            if self.mode == BY_VISITS:
                v = sorted(v, key=lambda x: -count[x[3]])
            seen = set()
            for x in v:
                if x[3] not in seen and len(seen) < 100:
                    seen.add(x[3])
                    self._page(node, x)
        for n in self._walk(node):
            n.expanded = bool(n.children) and self._path(n) in self._open

    def _add(self, parent, name, icon, uri='', tip=None):
        n = TreeNode(uri, name, icon, parent.depth + 1, parent, False)
        n.loaded = True
        parent.children.append(n)
        if tip:
            self.tips[id(n)] = tip
        return n

    def _page(self, parent, v):
        page = self._add(parent, ' '.join(v[2].split()), 'text-html' if not v[3].startswith('file:') else self._file_icon(v[3]), v[3],
                         '%s\n%s' % (v[2], v[3] if not v[3].startswith('file:') else ns.win_path(v[3], full=True)))
        return page

    @staticmethod
    def _file_icon(uri):
        ct = Gio.content_type_guess(Gio.File.new_for_uri(uri).get_path() or '', None)[0]
        names = Gio.content_type_get_icon(ct)
        th = Gtk.IconTheme.get_default()
        for n in names.get_names() if isinstance(names, Gio.ThemedIcon) else ():
            if th.has_icon(n):
                return n
        return 'text-x-generic'

    def _sites(self, parent, visits):
        sites = {}
        for v in visits:
            sites.setdefault(v[1], {}).setdefault(v[3], v)
        for name in sorted(sites, key=str.casefold):
            s = self._add(parent, name, 'computer' if name == COMPUTER else 'ment2k-history-site', tip=name)
            for v in sorted(sites[name].values(), key=lambda v: v[2].casefold()):
                self._page(s, v)

    def _walk(self, n):
        for c in n.children:
            yield c
            yield from self._walk(c)

    def _path(self, n):
        out = []
        while n is not None and n is not self.root:
            out.insert(0, n.name)
            n = n.parent
        return tuple(out)

    def reload(self):
        """Read both lists again; the browser's in a thread, it can be large."""
        since = time.mktime((datetime.date.today() - datetime.timedelta(days=DAYS_KEPT)).timetuple())
        files = read_files(since)
        self._run += 1
        run = self._run

        def work():
            pages = read_pages(since)
            GLib.idle_add(done, pages)

        def done(pages):
            if run == self._run:
                self.visits = sorted(files + pages, key=lambda v: -v[0])
                self._refill()
            return False
        threading.Thread(target=work, daemon=True).start()

    def set_mode(self, mode):
        self.mode = mode
        self._refill()

    def _refill(self):
        sel = self._path(self.selected) if self.selected is not None else None
        self._load(self.root)
        self.selected = next((n for n in self._walk(self.root) if self._path(n) == sel), None)
        self._rebuild()

    def _toggle(self, n):
        super()._toggle(n)
        (self._open.add if n.expanded else self._open.discard)(self._path(n))

    # ---- how it looks and answers
    def _rebuild(self):
        rows = []

        def walk(n):
            for c in n.children:
                rows.append(c)
                if c.expanded:
                    walk(c)
        walk(self.root)
        self.rows = rows
        self.set_size(1, len(rows) * ROW_H + 4)          # long titles end in "...", the bar never scrolls sideways
        self.queue_draw()

    def _x(self, n):
        return 4 + (n.depth - 1) * self.INDENT

    def _draw(self, w, cr):
        bw = self.get_bin_window()
        if not Gtk.cairo_should_draw_window(cr, bw):
            return False
        Gtk.cairo_transform_to_window(cr, w, bw)
        ok, clip = Gdk.cairo_get_clip_rectangle(cr)
        if not ok:
            return False
        D.fill(cr, clip.x, clip.y, clip.width, clip.height, D.WINDOW)
        focused, scale, width = self.has_focus(), self.get_scale_factor(), self.get_allocated_width()
        for i in range(max(0, (clip.y - 2) // ROW_H - 1), min(len(self.rows), (clip.y + clip.height) // ROW_H + 2)):
            n = self.rows[i]
            x, y = self._x(n), 2 + i * ROW_H
            icon = 'ment2k-history-site-open' if n.expanded and n.icon == 'ment2k-history-site' else n.icon
            D.paint_icon(cr, D.icon_surface(icon, 16, scale), x, y, False, False, 16)
            lo = D.layout(self, n.name)
            lx, room = x + 19, width - x - 19 - 6
            if D.text_size(lo)[0] > room > 0:
                lo.set_width(room * Pango.SCALE)
                lo.set_ellipsize(Pango.EllipsizeMode.END)
            tw = min(D.text_size(lo)[0], max(room, 0))
            sel = n is self.selected
            if sel:
                D.fill(cr, lx, y + 1, tw + 4, ROW_H - 2, D.SEL if focused else D.FACE)
            D.draw_layout(cr, lo, lx + 2, y + 2, D.SELTEXT if sel and focused else D.TEXT)
            if sel and focused:
                _focus_rect(cr, lx, y + 1, tw + 4, ROW_H - 2, True)
        return False

    def _use(self, n):
        if n.children:
            self._toggle(n)
        elif n.uri:
            self.emit('open-item', n.uri)

    def _press(self, w, ev):
        self.grab_focus()
        n = self._row_at(ev.y)
        if n is None or ev.type != Gdk.EventType.BUTTON_PRESS:
            return True
        self.selected = n
        self.queue_draw()
        if ev.button == 1:
            self._use(n)
        elif ev.button == 3:
            self._menu(n, ev)
        return True

    def _menu(self, n, ev):
        m = Gtk.Menu()
        items = [('_Open', lambda: self._use(n))] if n.uri else [('Coll_apse' if n.expanded else 'Exp_and', lambda: self._use(n))]
        if n.uri:
            items.append(('_Copy', lambda: Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(n.uri, -1)))
        for text, fn in items:
            mi = Gtk.MenuItem.new_with_mnemonic(text)
            mi.set_sensitive(bool(n.uri or n.children))
            mi.connect('activate', lambda w, f=fn: f())
            m.append(mi)
        m.show_all()
        m.attach_to_widget(self, None)
        if ev is not None:
            m.popup_at_pointer(ev)
        else:
            r = Gdk.Rectangle()
            r.x, r.y, r.width, r.height = self.selected_rect()
            m.popup_at_rect(self.get_bin_window(), r, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, None)

    def _key(self, w, ev):
        k, n = ev.keyval, self.selected
        if n is not None and k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self._use(n)
            return True
        if n is not None and (k == Gdk.KEY_Menu or (k == Gdk.KEY_F10 and ev.state & Gdk.ModifierType.SHIFT_MASK)):
            self._menu(n, None)
            return True
        if n is not None and k == Gdk.KEY_Left and not n.expanded and n.parent is self.root:
            return True
        return super()._key(w, ev)

    def _tip(self, w, x, y, keyboard, tip):
        n = self._row_at(y + self.get_vadjustment().get_value()) if not keyboard else self.selected
        t = self.tips.get(id(n)) if n is not None else None
        if t:
            tip.set_text(t)
        return bool(t)


class ViewButton(TbButton):
    """A flat button with a word and an arrow, no picture."""

    def main_w(self):
        return 6 + self._text_w() + 4 + 5 + 6

    def _draw(self, w, cr):
        a = self.get_allocation()
        D.fill(cr, 0, 0, a.width, a.height, D.FACE)
        off = 1 if self.pressed else 0
        if self.pressed:
            D.sunken_thin(cr, 0, 0, a.width, a.height)
        elif self.hot:
            D.raised_thin(cr, 0, 0, a.width, a.height)
        lo = self._lo or D.layout(self, self.label)
        D.draw_layout(cr, lo, 6 + off, (a.height - D.text_size(lo)[1]) // 2 + off, D.TEXT)
        D.arrow_down(cr, 6 + self._text_w() + 4 + off, 9 + off, D.TEXT)
        return False


class HistoryBar(Gtk.Box):
    """View and Search above the list. `frame` puts the sunken edge around it."""

    def __init__(self, frame):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.tree = HistoryTree()
        row = Gtk.Box()
        self.view = ViewButton('views', 'View', arrow=True)
        self.view.connect('dropdown', self._view_menu)
        search = TbButton('search', 'Search')
        search.connect('clicked', lambda b: self._show_search(not self.row.get_visible()))
        row.pack_start(self.view, False, False, 0)
        row.pack_start(search, False, False, 0)
        self.pack_start(row, False, False, 1)
        self.row = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3, border_width=4)
        lab = Gtk.Label(label='Search _for:', use_underline=True, xalign=0)
        self.entry = Gtk.Entry()
        self.entry.set_width_chars(8)
        lab.set_mnemonic_widget(self.entry)
        self.entry.connect('activate', lambda e: self._search())
        # shdoclc's dialog 3211: both buttons below the right end of the field, grey until there is something to search for or to stop
        lab.set_text_with_mnemonic('_Search for:')
        now, stop = Gtk.Button(label='Search Now'), Gtk.Button(label='Stop')
        both = Gtk.Box(spacing=8, halign=Gtk.Align.END)
        narrow = Gtk.CssProvider()
        narrow.load_from_data(b'button { padding-left: 2px; padding-right: 2px; min-width: 0; }')
        for b in (now, stop):
            b.set_size_request(75, 23)
            b.get_style_context().add_provider(narrow, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 50)
            b.set_sensitive(False)
            b.show()
            both.pack_start(b, False, False, 0)
        self.entry.connect('changed', lambda e: now.set_sensitive(bool(e.get_text().strip())))
        now.connect('clicked', lambda b: self._search())
        for w in (lab, self.entry, both):
            w.show()
            self.row.pack_start(w, False, False, 0)
        self.row.set_no_show_all(True)
        self.pack_start(self.row, False, False, 0)
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.add(self.tree)
        self.pack_start(frame(sw), True, True, 0)

    def opened(self):
        self.tree.reload()
        self.tree.grab_focus()

    def _view_menu(self, b, ev):
        m = Gtk.Menu()
        first = None
        for text, mode in VIEWS:
            mi = Gtk.RadioMenuItem.new_with_mnemonic_from_widget(first, text)
            first = first or mi
            mi.set_active(mode == self.tree.mode)
            mi.connect('toggled', lambda w, k=mode: w.get_active() and self._set_mode(k))
            m.append(mi)
        m.show_all()
        m.attach_to_widget(b, None)
        popup_at(m, b, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, None)

    def _set_mode(self, mode):
        self._show_search(False)
        self.tree.set_mode(mode)

    def _show_search(self, on):
        self.row.set_visible(on)
        if on:
            self.entry.grab_focus()
        elif self.tree.find:
            self.tree.find = ''
            self.tree._refill()

    def _search(self):
        self.tree.find = self.entry.get_text().strip().casefold()
        self.tree._refill()
