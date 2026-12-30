"""Fax Queue (faxqueue.exe): the faxes that wait, are sent or are received; menu 201, the properties of one (box 801) and the choice of a
fax printer (box 701).

  paneless-cpl2 faxqueue [PRINTER]

The Fax Service tells every change; the texts of other users' faxes stay with them (an administrator sees all)."""
import json
import time

import cupsinfo
import faxcore
import printadmin as pa
import tapirules
import paneless_region as region
from cplbase import Gtk, Gdk, GLib, Pango, dry_spawn, message, sunken
from paneless_menu import popup_at
from printqueue import StatusBar, _only_one
from w2kdlg import DlgPage, S, dialog, mnemonic

COLS = ((1007, 180), (1008, 60), (1009, 110), (1010, 80), (1011, 60), (1012, 50), (1013, 120), (1014, 90))


def T(n, *a):
    s = S('faxqueue', n).replace('\\n', '\n')
    for v in a:
        s = s.replace('%s', str(v), 1)
    return s


def when(t):
    return '%s %s' % (region.clock(t), region.short_date(t)) if t else ''


class Row:
    def __init__(self, j):
        self.j = j
        self.id = j['id'] or 'in-%s' % j.get('port')
        recv = j['type'] == 'receive'
        self.name = T(1028) if recv else j.get('document') or T(1020)
        self.kind = T(1026 if recv else 1025)
        st, doing = j['state'], j.get('doing')
        if st == 'sending':
            s = T(1029, j.get('shown', '')).rstrip(': ') if doing == 'dialing' else T(faxcore.DOING.get(doing, 1045))
        elif recv:
            s = T(1031 if doing in ('connected', 'received') else 1051)
        elif st == 'failed':
            s = (T(faxcore.WHY[j['result']]) + ' ' if j.get('result') in faxcore.WHY else '') + T(1024)
        elif st == 'retrying':
            s = (T(faxcore.WHY[j['result']]) if j.get('result') in faxcore.WHY else '') + T(1023)
        else:
            s = ''
        self.status = (s + (T(1022) if j.get('paused') else '')).strip()
        self.owner = j['owner']
        self.bytes = j['size'] or 0
        self.size = size(self.bytes) if not recv else ''
        self.count = j['pages'] or 0
        self.pages = ('%d/%d' % (min(j['page'], self.count), self.count) if st == 'sending' and j.get('page') else str(self.count or ''))
        self.due = j.get('due') or 0
        self.time = '' if recv else T(1056) if self.due <= time.time() + 1 else when(self.due)
        self.port = j.get('port') or ''

    def cells(self):
        return [self.name, self.kind, self.status, self.owner, self.size, self.pages, self.time, self.port]


SORT = ('name', 'kind', 'status', 'owner', 'bytes', 'count', 'due', 'port')


def size(n):
    for k, unit in ((1 << 30, 1055), (1 << 20, 1054), (1 << 10, 1053)):
        if n >= k:
            v = n / k
            return T(unit, ('%.2f' if v < 10 else '%.1f' if v < 100 else '%.0f') % v)
    return T(1052, n)


class FaxQueue(Gtk.Window):
    def __init__(self, printer=''):
        super().__init__(title=T(1001))
        self.printer = printer
        self.rows, self.setting, self.deleting, self.asking, self.again = [], False, set(), False, False
        self.state = {'paused': False, 'admin': False, 'devices': []}
        self.set_icon_name('paneless-faxqueue')
        self.set_default_size(720, 240)
        self.connect('destroy', lambda *_: Gtk.main_quit())
        self.connect('key-press-event', self.key)
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(v)
        self.bar = StatusBar()
        fm, dm, vm, hm = Gtk.Menu(), Gtk.Menu(), Gtk.Menu(), Gtk.Menu()
        self.fm, self.dm = fm, dm
        sep = lambda m: m.append(Gtk.SeparatorMenuItem())                              # noqa: E731
        self.mi_def = self.item(fm, 'Se&t As Default Printer', self.default, 1302, False)
        sep(fm)
        self.mi_pause = self.item(fm, 'P&ause Faxing', self.pause, 1303, False)
        self.mi_all = self.item(fm, 'Cance&l All Faxes', self.cancel_all, 1304)
        sep(fm)
        self.mi_share = self.item(fm, 'S&haring', lambda: self.with_printer(lambda q: dry_spawn(cupsinfo.cmd_properties(q, 'Sharing'))), 1305)
        sep(fm)
        self.mi_prop = self.item(fm, 'P&roperties', lambda: self.with_printer(lambda q: dry_spawn(cupsinfo.cmd_properties(q))), 1306)
        sep(fm)
        self.item(fm, '&Close', self.destroy, 1307)
        self.mi_hold = self.item(dm, 'P&ause', lambda: self.each('pause'), 1308)
        self.mi_res = self.item(dm, 'R&esume', lambda: self.each('resume'), 1309)
        sep(dm)
        self.mi_cancel = self.item(dm, '&Cancel', self.cancel, 1311)
        sep(dm)
        self.mi_docp = self.item(dm, 'P&roperties', self.properties, 1312)
        self.mi_bar = self.item(vm, '&Status Bar', lambda: self.bar.set_visible(self.mi_bar.get_active()), 1314, True)
        self.item(vm, 'Re&fresh', self.refresh, 1315)
        self.item(hm, '&Help Topics', lambda: dry_spawn(['paneless-help', 'fax_queue_welcome.htm']), 1316)
        sep(hm)
        self.item(hm, '&About', lambda: dry_spawn(['winver', T(1016)]), 1317)
        mb = Gtk.MenuBar()
        for t, m in (('&Fax', fm), ('&Document', dm), ('&View', vm), ('&Help', hm)):
            mi = Gtk.MenuItem.new_with_mnemonic(mnemonic(t))
            mi.set_submenu(m)
            m.connect('show', lambda *_: self.menus())
            m.connect('hide', lambda *_: self.bar.put(help=''))
            mb.append(mi)
        v.pack_start(mb, False, False, 0)
        self.store = Gtk.ListStore(object, *([str] * len(COLS)))
        tv = self.tv = Gtk.TreeView(model=self.store, enable_search=False, rubber_banding=True)
        tv.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
        for i, (n, width) in enumerate(COLS):
            r = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END, ypad=1)
            c = Gtk.TreeViewColumn(T(n), r, text=i + 1)
            c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            c.set_fixed_width(width)
            c.set_resizable(True)
            c.set_sort_column_id(i + 1)
            self.store.set_sort_func(i + 1, self.compare, SORT[i])
            tv.append_column(c)
        self.store.connect('sort-column-changed', lambda *_: [c.set_sort_indicator(False) for c in tv.get_columns()])
        tv.connect('row-activated', lambda *_: self.properties())
        tv.connect('button-press-event', self.button)
        tv.connect('popup-menu', lambda *_: self.popup(None) or True)
        v.pack_start(sunken(tv), True, True, 0)
        v.pack_end(self.bar, False, False, 0)
        self.show_all()
        tv.grab_focus()
        faxcore.on_change(lambda _w: self.refresh())
        self.refresh()
        GLib.timeout_add_seconds(2, self.tick)

    def item(self, menu, text, cb, sid, check=None):
        text = mnemonic(text)
        mi = Gtk.MenuItem.new_with_mnemonic(text) if check is None else Gtk.CheckMenuItem.new_with_mnemonic(text)
        if check is not None:
            mi.set_active(check)
        mi.connect('activate', lambda w: None if self.setting else cb())
        mi.connect('select', lambda w: self.bar.put(help=T(sid)))
        mi.connect('deselect', lambda w: self.bar.put(help=''))
        menu.append(mi)
        return mi

    # ---- data
    def tick(self):
        """pages and connections do not always make a signal; ask only while something is going on"""
        if any(r.j['state'] in ('sending', 'receiving') for r in self.rows) or any((r.due or 0) < time.time() for r in self.rows):
            self.refresh()
        return True

    def refresh(self):
        if self.asking:
            self.again = True
            return
        self.asking, got = True, {}

        def answer(con, res, k):
            try:
                got[k] = json.loads(con.call_finish(res).unpack()[0])
            except GLib.Error as e:
                got['error'] = e
            if k == 'Queue' or 'error' in got:
                self.asking = False
                self.fill(got)
                if self.again:
                    self.again = False
                    self.refresh()
            else:
                ask('Queue')

        def ask(k):
            faxcore.bus().call(faxcore.NAME, faxcore.PATH, faxcore.NAME, k, None, None, 0, 25000, None, answer, k)
        ask('Status')

    def fill(self, got):
        if 'error' in got:
            self.set_title(T(1001) + T(1003))
            self.rows, self.state = [], {'paused': False, 'admin': False, 'devices': []}
        else:
            self.state = got['Status']
            self.rows = [Row(j) for j in got['Queue']]
            self.set_title(T(1001) + (T(1006) if self.state['paused'] else ''))
        new = {r.id: r for r in self.rows}
        self.deleting &= set(new)
        for i in self.deleting:
            new[i].status = T(1021).strip()
        it = self.store.get_iter_first()
        while it is not None:
            r = new.pop(self.store[it][0].id, None)
            if r is None:
                it = it if self.store.remove(it) else None
                continue
            self.store.set(it, dict(enumerate([r] + r.cells())))
            it = self.store.iter_next(it)
        for r in new.values():
            self.store.append([r] + r.cells())
        self.menus()

    def compare(self, m, a, b, field):
        a, b = m[a][0], m[b][0]
        if a is None or b is None:
            return 0
        x, y = getattr(a, field), getattr(b, field)
        if isinstance(x, str):
            x, y = x.casefold(), y.casefold()
        return (x > y) - (x < y)

    def selected(self):
        m, paths = self.tv.get_selection().get_selected_rows()
        return [m[p][0] for p in paths]

    # ---- menus
    def menus(self):
        js, here = self.selected(), self.get_title() != T(1001) + T(1003)
        have = faxcore.printers()
        self.setting = True
        self.mi_def.set_active(bool(have) and cupsinfo.default_printer() in have)
        self.mi_pause.set_active(self.state['paused'])
        self.setting = False
        self.mi_def.set_sensitive(bool(have))
        self.mi_share.set_sensitive(bool(have))
        self.mi_prop.set_sensitive(bool(have))
        self.mi_pause.set_sensitive(here and self.state['admin'])
        mine = [r for r in js if r.j['mine'] and r.j['type'] == 'send']
        self.mi_all.set_sensitive(here and any(r.j['mine'] for r in self.rows))
        self.mi_hold.set_sensitive(any(not r.j.get('paused') and r.j['state'] != 'failed' for r in mine))
        self.mi_res.set_sensitive(any(r.j.get('paused') or r.j['state'] == 'failed' for r in mine))
        self.mi_cancel.set_sensitive(any(r.j['mine'] for r in js))
        self.mi_docp.set_sensitive(bool(js))

    def button(self, tv, ev):
        if ev.button != 3 or ev.type != Gdk.EventType.BUTTON_PRESS or ev.window != tv.get_bin_window():
            return False
        hit, sel = tv.get_path_at_pos(int(ev.x), int(ev.y)), tv.get_selection()
        if hit is None:
            sel.unselect_all()
        elif not sel.path_is_selected(hit[0]):
            sel.unselect_all()
            sel.select_path(hit[0])
        self.popup(ev)
        return True

    def popup(self, ev):
        self.menus()
        m = self.dm if self.selected() else self.fm
        m.popup_at_pointer(ev) if ev is not None else popup_at(m, self.tv, Gdk.Gravity.NORTH_WEST, Gdk.Gravity.NORTH_WEST, None)

    def key(self, _w, ev):
        if ev.keyval == Gdk.KEY_F5:
            self.refresh()
        elif ev.keyval in (Gdk.KEY_Delete, Gdk.KEY_KP_Delete) and self.selected():
            self.cancel()
        elif ev.keyval == Gdk.KEY_F1:
            dry_spawn(['paneless-help', 'fax_queue_welcome.htm'])
        else:
            return False
        return True

    # ---- commands
    def do(self, f):
        try:
            f()
        except faxcore.FaxError as e:
            message(self, str(e), Gtk.MessageType.ERROR, T(1016))
        self.refresh()

    def each(self, what):
        rows = [r for r in self.selected() if r.j['mine'] and r.j['type'] == 'send']
        if what == 'pause':
            rows = [r for r in rows if not r.j.get('paused')]
        self.do(lambda: [faxcore.control(r.id, what) for r in rows])

    def drop_rows(self, rows):
        for r in rows:
            self.deleting.add(r.id)

        def go():
            for r in rows:
                if r.j['type'] == 'send':
                    faxcore.control(r.id, 'cancel')
                else:
                    dev = next((d['id'] for d in self.state['devices'] if d['state'] == 'receiving'), None)
                    dev and faxcore.call('Hangup', GLib.Variant('(s)', (dev,)))
        self.do(go)

    def cancel(self):
        self.drop_rows([r for r in self.selected() if r.j['mine']])

    def cancel_all(self):
        self.drop_rows([r for r in self.rows if r.j['mine']])

    def pause(self):
        self.do(lambda: faxcore.call('Pause', GLib.Variant('(b)', (not self.state['paused'],))))

    def with_printer(self, f):
        """the printer this window was opened for; with several the box Fax Printers asks"""
        have = faxcore.printers()
        if self.printer in have:
            return f(self.printer)
        if len(have) == 1:
            return f(have[0])
        if not have:
            return None
        d = dialog(self, 'faxqueue', '701', buttons=())
        tapirules.table(d.page.w[702], [('', 150)], [(q, q.replace('_', ' ')) for q in have])
        d.page.w[702].set_headers_visible(False)
        d.page.w[702].get_selection().select_path(0)
        d.page.w[702].connect('row-activated', lambda *_: d.response(Gtk.ResponseType.OK))
        d.page.show_all()
        r, i = d.run(), tapirules.row_of(d.page.w[702])
        d.destroy()
        return f(have[i]) if r == Gtk.ResponseType.OK and i is not None else None

    def default(self):
        def f(q):
            err = pa.change(['lpoptions', '-d', q])
            if err:
                message(self, err, Gtk.MessageType.ERROR, T(1016))
        self.with_printer(f)

    def properties(self):
        for r in self.selected()[:1]:
            Properties(self, r)


class Properties(Gtk.Dialog):
    """box 801 as the one page of a property sheet"""

    def __init__(self, parent, r):
        from cplbase import cpl
        super().__init__(title='%s Properties' % r.name, transient_for=parent, modal=True)
        self.get_style_context().add_class('w97-face')
        self.set_resizable(False)
        self.set_icon_name('paneless-faxqueue')
        j = r.j
        p = DlgPage('faxqueue', '801')
        to, me = j.get('recipient') or {}, j.get('sender') or {}
        for cid, t in ((803, r.name), (806, to.get('name', '')), (808, j.get('shown', '')), (811, me.get('name', '')), (813, me.get('company', '')),
                       (815, me.get('department', '')), (817, j.get('billing', '')), (820, r.kind), (822, r.status), (824, r.pages), (826, r.size), (828, r.time)):
            p.text(cid, t)
            p.w[cid].set_ellipsize(Pango.EllipsizeMode.END)
        nb = Gtk.Notebook()
        nb.append_page(p, Gtk.Label(label=p.title))
        box = self.get_content_area()
        nb.set_margin_start(6), nb.set_margin_end(6), nb.set_margin_top(7)
        box.pack_start(nb, False, False, 0)
        from wizard97 import sized
        row = Gtk.Box(spacing=6, margin=6, margin_top=7, halign=Gtk.Align.END)
        ok = sized('OK', self.destroy)
        ok.set_can_default(True)
        row.pack_start(ok, False, False, 0)
        row.pack_start(sized('Cancel', self.destroy), False, False, 0)
        box.pack_start(row, False, False, 0)
        self.get_action_area().set_no_show_all(True)
        self.get_action_area().hide()
        self.connect('response', lambda *_: self.destroy())
        self.show_all()
        ok.grab_default()
        ok.grab_focus()


def show(printer=''):
    mine, bus = _only_one('fax\n')
    if not mine:
        return None
    w = FaxQueue(printer)
    if bus is not None:
        from gi.repository import Gio, GdkX11

        def present(*a):
            a[-1].return_value(None)
            w.present_with_time(GdkX11.x11_get_server_time(w.get_window()))
        bus.register_object('/q', Gio.DBusNodeInfo.new_for_xml('<node><interface name="org.paneless.PrintQueue"><method name="Present"/></interface></node>').interfaces[0], present, None, None)
    return w
