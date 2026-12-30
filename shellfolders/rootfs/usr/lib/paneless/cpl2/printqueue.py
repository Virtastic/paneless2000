"""The printer window: a printer's documents (printui.dll menu 403, strings 502-803 and 14336-14873, dialog 506).

  paneless-cpl2 printqueue QUEUE

CUPS is asked every two seconds (cupsipp.py, one short question over its own socket) while the window is open. Changes go
through lp, cancel, cupsenable and cupsdisable (printadmin.change: as the user first; when CUPS refuses, polkit asks for the
password). Greyed because CUPS has nothing for it: Connect, Notify.
"""
import calendar
import paneless_scheme
import re
import threading
import time

from cplbase import Gtk, Gdk, GLib, Pango, dry_spawn, edge, fill, FACE, message, sunken, surface, cpl
from gi.repository import Gio
import paneless_a11y as a11y  # noqa: E402
from paneless_menu import popup_at
import paneless_region as region
import cupsinfo
import cupsipp
import printadmin as pa
import printhours
from printerprops import QSheet, missing, wait
from w2kdlg import DlgPage, Etched, S, add_page, fit_sheet, mx

T = lambda n, d: S('printui', n, d)
PENDING, HELD, PROCESSING, STOPPED = 3, 4, 5, 6
SCHEDULED = re.compile(r'^(\d\d?):(\d\d)(:\d\d)?$')
NAMED = ('day-time', 'evening', 'night', 'weekend', 'second-shift', 'third-shift')


def size_text(k):
    """StrFormatByteSize for a size in KB, which is all CUPS keeps"""
    if k < 1024:
        return '%d KB' % k
    v, unit = k / 1024.0, 'MB'
    if v >= 1024:
        v, unit = v / 1024.0, 'GB'
    return ('%.2f %s' if v < 10 else '%.1f %s' if v < 100 else '%.0f %s') % (v, unit)


def when(t):
    return '%s %s' % (region.clock(t), region.short_date(t)) if t else ''


class Job:
    def __init__(self, a, port, printer_words):
        one = lambda k, d=None: (a.get(k) or [d])[0]
        num = lambda k: one(k) if isinstance(one(k), int) else 0
        self.id = one('job-id')
        self.state = one('job-state', PENDING)
        self.reasons = [r for r in a.get('job-state-reasons', []) if r]
        hidden = T(14346, 'Not Available')                 # CUPS keeps other people's documents to itself
        self.name, self.owner = one('job-name') or hidden, one('job-originating-user-name') or hidden
        self.hold = one('job-hold-until') or 'no-hold'
        self.wait = one('paneless-wait') == 'yes'
        self.scheduled = self.state == HELD and bool(self.wait or SCHEDULED.match(self.hold) or self.hold in NAMED)
        self.only = printhours.parse(one('paneless-only'))
        self.paused = self.state == HELD and not self.scheduled and 'job-incoming' not in self.reasons
        self.priority, self.format = num('job-priority') or 50, one('document-format') or ''
        self.k, self.time = num('job-k-octets'), num('time-at-creation')
        done, total = num('job-impressions-completed') or num('job-media-sheets-completed'), num('job-impressions')
        words = []
        if 'job-incoming' in self.reasons:
            words.append(T(14361, 'Spooling'))
        elif self.paused:
            words.append(T(14359, 'Paused'))
        elif self.state == PROCESSING:
            words += printer_words + [T(14344, 'Printing')]
        elif self.state == STOPPED:
            words += printer_words or [T(14360, 'Error')]
        self.status = ' - '.join(words)
        on_printer = self.state in (PROCESSING, STOPPED)
        self.pages = ('%d/%d' % (done, total) if total else str(done)) if on_printer and done else str(total or '')
        kd = num('job-k-octets-processed')
        self.size = (size_text(kd) + '/' if on_printer and 0 < kd < self.k else '') + size_text(self.k)
        self.submitted = when(self.time)
        self.port = port if on_printer else ''             # a waiting document has no port yet


def ask_cups(queue):
    """-> dict for the window; never raises"""
    try:
        at = cupsipp.printer(queue)
        raw = cupsipp.jobs(queue)
    except cupsipp.IppError as e:
        return {'lost': T(14871, 'Printer not found on server, unable to connect') if e.status == cupsipp.NOT_FOUND else
                T(14872, 'Access denied, unable to connect')}
    except cupsipp.Unreachable:
        return {'lost': T(14873, 'Unable to connect')}
    closed = (at.get('printer-state-message') or [''])[0] == printhours.CLOSED      # outside its hours: the documents wait, nobody paused it
    stopped = (at.get('printer-state') or [3])[0] == 5 and not closed
    offline = stopped and (at.get('printer-state-message') or [''])[0] == cupsinfo.OFFLINE
    reasons = ' '.join(r for r in at.get('printer-state-reasons', []) if r)
    words = [] if stopped or closed else [w for k, w in cupsinfo.REASONS if k in reasons and k != 'connecting-to-device'][:1]
    port = pa.port_name((at.get('device-uri') or [''])[0])[0]
    return {'lost': '', 'paused': stopped and not offline, 'offline': offline, 'words': words, 'port': port,
            'default': cupsinfo.default_printer() == queue, 'jobs': [Job(j, port, words) for j in raw]}


class StatusBar(Gtk.DrawingArea):
    """one sunken field and the size grip"""

    def __init__(self):
        super().__init__()
        a11y.text(self, lambda: self.help or self.text)
        self.set_size_request(-1, 20)
        self.text = self.help = ''
        self.connect('draw', self.draw)

    def put(self, text=None, help=None):
        if text is not None:
            self.text = text
        if help is not None:
            self.help = help
        self.queue_draw()

    def draw(self, w, cr):
        W = self.get_allocated_width()
        fill(cr, 0, 0, W, 20, FACE)
        if not self.help:
            edge(cr, 0, 2, W, 18, 'thin')
        lay = self.create_pango_layout(self.help or self.text)
        paneless_scheme.paint(cr, "ButtonText")
        cr.move_to(3, 4)
        from gi.repository import PangoCairo
        PangoCairo.show_layout(cr, lay)
        cr.set_antialias(1)
        for off in (0, 4, 8):
            for c, d in ((1, 0), (.5, 1), (.5, 2)):
                for k in range(12 - off - d):
                    cr.set_source_rgb(c, c, c)
                    cr.rectangle(W - 13 + off + d + k, 18 - k, 1, 1)
                    cr.fill()
        return True


COLS = (('Document Name', 14605, 180, 0), ('Status', 14603, 90, 0), ('Owner', 14595, 80, 0), ('Pages', 14612, 50, 0), ('Size', 14614, 90, 0),
        ('Submitted', 14608, 140, 0), ('Port', 14594, 70, 0))
SORT = ('name', 'status', 'owner', 'pages', 'k', 'time', 'port')


class QueueWindow(Gtk.Window):
    def __init__(self, queue):
        super().__init__()
        self.q, self.name = queue, queue.replace('_', ' ')
        self.state = {'lost': '', 'paused': False, 'offline': False, 'default': False, 'jobs': []}
        self.deleting, self.busy, self.asking, self.again, self.alive, self.iconified = set(), 0, False, False, True, False
        self.set_icon_name('paneless-printer')
        self.set_default_size(712, 216)
        self.connect('destroy', self.gone)
        self.connect('key-press-event', self.key)
        self.connect('window-state-event', self.window_state)
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(v)
        self.bar = StatusBar()
        mb = Gtk.MenuBar()
        self.pm, self.dm = self.printer_menu(), self.document_menu()
        view = Gtk.Menu()
        self.mi_bar = self.item(view, '_Status Bar', lambda: self.bar.set_visible(self.mi_bar.get_active()), 702, check=True)
        self.item(view, 'Re_fresh', self.refresh, 507)
        hm = Gtk.Menu()
        self.item(hm, '_Help Topics', lambda: dry_spawn(['paneless-help']), 802)
        hm.append(Gtk.SeparatorMenuItem())
        self.item(hm, '_About Windows', lambda: dry_spawn(['winver']), 803)
        for t, m in (('_Printer', self.pm), ('_Document', self.dm), ('_View', view), ('_Help', hm)):
            mi = Gtk.MenuItem.new_with_mnemonic(t)
            mi.set_submenu(m)
            m.connect('show', lambda *_: self.menus())
            m.connect('hide', lambda *_: self.bar.put(help=''))
            mb.append(mi)
        v.pack_start(mb, False, False, 0)
        self.store = Gtk.ListStore(object, *([str] * len(COLS)))
        tv = self.tv = Gtk.TreeView(model=self.store, enable_search=False, rubber_banding=True)
        tv.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
        doc = surface('printui-424-16', 'ico')
        for i, (title, sid, width, al) in enumerate(COLS):
            c = Gtk.TreeViewColumn(T(sid, title))
            if i == 0:
                r = Gtk.CellRendererPixbuf(ypad=0)
                r.set_property('surface', doc)
                c.pack_start(r, False)
            r = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END, ypad=1)
            c.pack_start(r, True)
            c.add_attribute(r, 'text', i + 1)
            c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            c.set_fixed_width(width)
            c.set_resizable(True)
            c.set_sort_column_id(i + 1)
            self.store.set_sort_func(i + 1, self.compare, SORT[i])
            tv.append_column(c)
        # printui.dll has no picture for a sort arrow; GTK turns its own on with every click
        self.store.connect('sort-column-changed', lambda *_: [c.set_sort_indicator(False) for c in tv.get_columns()])
        tv.connect('row-activated', lambda *_: self.properties())
        tv.connect('button-press-event', self.button)
        tv.connect('popup-menu', lambda *_: self.popup(None) or True)
        sw = sunken(tv)
        v.pack_start(sw, True, True, 0)
        v.pack_end(self.bar, False, False, 0)
        self.set_title('%s - %s' % (self.name, T(14864, 'Opening')))
        self.show_all()
        tv.grab_focus()
        self.refresh()
        self.timer = GLib.timeout_add(2000, self.tick)

    # ---- menus
    def item(self, menu, text, cb, sid, check=None):
        mi = Gtk.MenuItem.new_with_mnemonic(text) if check is None else Gtk.CheckMenuItem.new_with_mnemonic(text)
        if check is not None:
            mi.set_active(check)
        mi.connect('activate', lambda w: None if getattr(self, 'setting', False) else cb())
        help_ = T(sid, '')
        mi.connect('select', lambda w: self.bar.put(help=help_))
        mi.connect('deselect', lambda w: self.bar.put(help=''))
        menu.append(mi)
        return mi

    def printer_menu(self):
        m = Gtk.Menu()
        sep = lambda: m.append(Gtk.SeparatorMenuItem())
        self.item(m, 'C_onnect', lambda: None, 502).set_sensitive(False)
        sep()
        self.mi_def = self.item(m, 'Se_t As Default Printer', lambda: self.change([['lpoptions', '-d', self.q]]), 505, False)
        self.mi_pref = self.item(m, 'Printing Pre_ferences...', lambda: dry_spawn(cupsinfo.cmd_preferences(self.q)), 510)
        sep()
        self.mi_pause = self.item(m, 'P_ause Printing', lambda: self.change([cupsinfo.cmd_pause(self.q, not self.state['paused'])]), 503, False)
        self.mi_all = self.item(m, 'Cance_l All Documents', self.cancel_all, 504)
        sep()
        self.mi_share = self.item(m, 'S_haring...', lambda: dry_spawn(cupsinfo.cmd_properties(self.q, 'Sharing')), 506)
        self.mi_off = self.item(m, '_Use Printer Offline',
                                lambda: self.change([cupsinfo.cmd_pause(self.q, not self.state['offline'], True)]), 511, False)
        sep()
        self.mi_prop = self.item(m, 'P_roperties', lambda: dry_spawn(cupsinfo.cmd_properties(self.q)), 508)
        sep()
        self.item(m, '_Close', self.destroy, 509)
        return m

    def document_menu(self):
        m = Gtk.Menu()
        self.mi_hold = self.item(m, 'P_ause', lambda: self.on_jobs('hold'), 602)
        self.mi_res = self.item(m, 'R_esume', lambda: self.on_jobs('resume'), 603)
        self.mi_again = self.item(m, 'Re_start', lambda: self.on_jobs('restart'), 604)
        m.append(Gtk.SeparatorMenuItem())
        self.mi_cancel = self.item(m, '_Cancel', self.cancel, 605)
        m.append(Gtk.SeparatorMenuItem())
        self.mi_docp = self.item(m, 'P_roperties', self.properties, 606)
        return m

    def menus(self):
        """checks and greys as the printer stands now"""
        s, js = self.state, self.selected()
        self.setting = True
        self.mi_def.set_active(s['default']); self.mi_pause.set_active(s['paused']); self.mi_off.set_active(s['offline'])
        self.setting = False
        here = not s['lost']
        for mi in (self.mi_def, self.mi_pref, self.mi_pause, self.mi_share, self.mi_off, self.mi_prop):
            mi.set_sensitive(here)
        self.mi_all.set_sensitive(here and bool(s['jobs']))
        self.mi_hold.set_sensitive(any(not j.paused for j in js))
        self.mi_res.set_sensitive(any(j.paused for j in js))
        for mi in (self.mi_again, self.mi_cancel, self.mi_docp):
            mi.set_sensitive(bool(js))

    def button(self, tv, ev):
        if ev.button != 3 or ev.type != Gdk.EventType.BUTTON_PRESS:
            return False
        hit, sel = tv.get_path_at_pos(int(ev.x), int(ev.y)), tv.get_selection()
        if ev.window != tv.get_bin_window():
            return False
        if hit is None:
            sel.unselect_all()
        elif not sel.path_is_selected(hit[0]):
            sel.unselect_all(); sel.select_path(hit[0])
        self.popup(ev)
        return True

    def popup(self, ev):
        self.menus()
        m = self.dm if self.selected() else self.pm          # the menus of the menu bar themselves
        m.popup_at_pointer(ev) if ev is not None else popup_at(m, self.tv, Gdk.Gravity.NORTH_WEST, Gdk.Gravity.NORTH_WEST, None)

    def key(self, w, ev):
        if ev.keyval == Gdk.KEY_F5:
            self.refresh()
        elif ev.keyval in (Gdk.KEY_Delete, Gdk.KEY_KP_Delete) and self.selected():
            self.cancel()
        elif ev.keyval == Gdk.KEY_F1:
            dry_spawn(['paneless-help'])
        else:
            return False
        return True

    # ---- the list
    def compare(self, m, a, b, field):
        a, b = m[a][0], m[b][0]
        if a is None or b is None:
            return 0
        x, y = getattr(a, field), getattr(b, field)
        if field == 'pages':
            x, y = [int((re.findall(r'\d+', t) or ['0'])[-1]) for t in (x, y)]
        elif isinstance(x, str):
            x, y = x.casefold(), y.casefold()
        return (x > y) - (x < y) or (a.id > b.id) - (a.id < b.id)

    def selected(self):
        m, paths = self.tv.get_selection().get_selected_rows()
        return [m[p][0] for p in paths]

    def tick(self):
        self.count = getattr(self, 'count', 0) + 1
        if not self.iconified or self.count % 5 == 0:        # every 10 seconds while minimized
            self.refresh()
        return True

    def refresh(self):
        if self.asking:
            self.again = True
            return
        self.asking = True

        def run():
            r = ask_cups(self.q)
            GLib.idle_add(self.fill, r)
        threading.Thread(target=run, daemon=True).start()

    def fill(self, s):
        self.asking = False
        if not self.alive:
            return False
        if s['lost']:                                       # keep the last list out of reach: it is no longer true
            self.state.update(lost=s['lost'], jobs=[], paused=False, offline=False)
        else:
            self.state = s
        s = self.state
        jobs = {j.id: j for j in s['jobs']}
        self.deleting &= set(jobs)
        for i in self.deleting:
            jobs[i].status = T(14336, 'Deleting')
        it = self.store.get_iter_first()
        while it is not None:
            j = jobs.pop(self.store[it][0].id, None)
            if j is None:
                it = it if self.store.remove(it) else None
                continue
            row = self.row(j)
            if list(self.store[it])[1:] != row[1:] or self.store[it][0].__dict__ != j.__dict__:
                self.store.set(it, dict(enumerate(row)))
            it = self.store.iter_next(it)
        for i in sorted(jobs):
            self.store.append(self.row(jobs[i]))
        words = [s['lost']] if s['lost'] else ([T(14359, 'Paused')] if s['paused'] else []) + \
            ([T(15321, 'Use Printer Offline')] if s['offline'] else []) + s.get('words', [])
        self.set_title(' - '.join([self.name] + words))
        self.bar.put(T(14868, '%d document(s) in queue') % len(s['jobs']))
        self.menus()
        if self.again:
            self.again = False
            self.refresh()
        return False

    @staticmethod
    def row(j):
        return [j, j.name, j.status, j.owner, j.pages, j.size, j.submitted, j.port]

    # ---- changes
    def change(self, cmds, undo=None):
        """commands one after the other in a thread, the first error stops them"""
        self.busy += 1
        gw = self.get_window()
        gw and gw.set_cursor(Gdk.Cursor.new_from_name(self.get_display(), 'progress'))

        def run():
            err = ''
            for c in cmds:
                if callable(c):
                    err = c()
                    if err:
                        break
                    continue
                err = pa.change(c)
                if not err and cupsinfo.reason_lost(c):
                    err = pa.change(c)
                if re.search(r'not-possible|already|is not held|does not exist|not-found', err):    # it finished meanwhile
                    err = ''
                if err:
                    break
            GLib.idle_add(done, err)

        def done(err):
            self.busy -= 1
            if not self.alive:
                return False
            g = self.get_window()
            if g and not self.busy:
                g.set_cursor(None)
            if err:
                if undo:
                    undo()
                message(self, T(15108, 'Operation could not be completed.') + ' ' + err, Gtk.MessageType.ERROR, title=self.name)
            self.refresh()
            return False
        threading.Thread(target=run, daemon=True).start()

    def on_jobs(self, what):
        cmds = []
        for j in self.selected():
            n = str(j.id)
            if what == 'hold' and j.wait:                    # from now on it waits for somebody, not for its hours
                cmds.append(lambda i=j.id: pa.set_job(i, **{'paneless-wait': 'no'}))
            if what == 'hold' and not j.paused:
                cmds.append(['lp', '-i', n, '-H', 'hold'])
            elif what == 'resume' and j.paused:
                cmds.append(self.go_on(j))
            elif what == 'restart':                          # CUPS prints a document it takes up again from its first page
                if j.state != HELD:
                    cmds.append(['lp', '-i', n, '-H', 'hold'])
                cmds.append(self.go_on(j))
        if cmds:
            self.change(cmds)

    @staticmethod
    def go_on(j):
        """what lets a paused document go on: it still waits for its hours"""
        if printhours.inside(j.only):
            return ['lp', '-i', str(j.id), '-H', 'resume']
        return lambda: pa.set_job(j.id, **{'job-hold-until': printhours.hold(j.only), 'paneless-wait': 'yes'})

    def cancel(self):
        self.remove([j.id for j in self.selected()])

    def remove(self, ids):
        if ids:
            self.deleting |= set(ids)
            self.fill(dict(self.state))
            self.change([['cancel'] + [str(i) for i in ids]], lambda: self.deleting.difference_update(ids))

    def cancel_all(self):
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.WARNING, buttons=Gtk.ButtonsType.YES_NO,
                              text=T(15395, "Are you sure you want to cancel all documents for '%s'?") % self.name)
        d.set_title(T(15396, 'Printers'))
        r = d.run()
        d.destroy()
        if r == Gtk.ResponseType.YES:
            ids = [j.id for j in self.state['jobs']]
            self.deleting |= set(ids)
            self.fill(dict(self.state))
            self.change([cupsinfo.cmd_cancel_all(self.q)], lambda: self.deleting.difference_update(ids))

    def properties(self):
        for j in self.selected()[:1]:
            DocumentProperties(self, j)

    # ---- the window
    def window_state(self, w, ev):
        self.iconified = bool(ev.new_window_state & Gdk.WindowState.ICONIFIED)
        if not self.iconified and ev.changed_mask & Gdk.WindowState.ICONIFIED:
            self.refresh()

    def gone(self, *_):
        self.alive = False
        GLib.source_remove(self.timer)
        Gtk.main_quit()


def rule(_c=None):
    e = Etched('horz')
    e._fixed_h = 2
    return e


class DocumentProperties(QSheet):
    """dialog 506. The hours of the document are printhours.py's; a time another program gave it when it was sent is shown as their start."""

    def __init__(self, parent, j):
        super().__init__(T(15394, '%1 %2').replace('%1', j.name).replace('%2', T(15223, 'Properties')), 'paneless-printer', parent)
        self.win, self.j = parent, j
        from taskui import TimeField
        start = j.only or (0, 0)
        m = None if j.only else SCHEDULED.match(j.hold)
        if m:                                                # CUPS keeps these times in UTC
            t = time.localtime(calendar.timegm(time.gmtime()[:3] + (int(m.group(1)), int(m.group(2)), 0)))
            start = (t.tm_hour * 60 + t.tm_min, 0)
        field = lambda k: lambda c: TimeField(mx(65), printhours.hhmm(start[k]))
        p = self.p = DlgPage('printui', '506', custom={4509: field(0), 4510: field(1), 3571: rule})
        add_page(self, p)
        for cid, t in ((4220, j.name), (4219, j.size), (4225, j.pages), (4224, 'RAW' if j.format.endswith('cups-raw') else j.format),
                       (4223, T(14346, 'Not Available')), (4226, j.owner), (4222, j.submitted)):
            p.text(cid, t)
            p.w[cid].set_ellipsize(Pango.EllipsizeMode.END)
        for cid in (4230, 3564):
            p.sensitive(cid, False)
        tb = p.w[4231]
        tb.set_range(1, 99)
        tb.set_increments(1, 10)
        tb.set_value(min(99, j.priority))
        self.prio = int(tb.get_value())
        p.text(4229, str(self.prio))
        tb.connect('value-changed', lambda w: (p.text(4229, str(int(w.get_value()))), self.changed()))
        timed = j.scheduled or j.only is not None
        p.check(4201 if timed else 4232, True)
        self.hours = self.typed()
        if j.state not in (PENDING, HELD):                   # CUPS changes nothing on a document that is being printed
            for cid in (4231, 4232, 4201):
                p.sensitive(cid, False)

        def hours(*_):
            for cid in (4509, 4510, 3568):
                p.sensitive(cid, p.check(4201) and j.state in (PENDING, HELD))
        hours()
        p.w[4201].connect('toggled', hours)
        p.w[4201].connect('toggled', self.changed)
        p.w[4509].cb = p.w[4510].cb = self.changed
        fit_sheet(self)
        self.show_all()
        self.loading = False

    def typed(self):
        """the hours in the window; None = no time restriction"""
        r = tuple(printhours.minute(self.p.w[c].get()) for c in (4509, 4510))
        return r if self.p.check(4201) and r[0] != r[1] else None

    def save(self):
        cmds, n, j = [], str(self.j.id), self.j
        prio, hours = int(self.p.w[4231].get_value()), self.typed()
        if prio != self.prio:
            cmds.append(['lp', '-i', n, '-q', str(prio)])
        for c in cmds:
            err = wait(self, lambda: pa.change(c))
            if err:
                return err
        if hours != self.hours:
            new = {'paneless-only': printhours.text(hours)}
            if not j.paused:
                now = printhours.inside(hours)
                new.update({'job-hold-until': 'no-hold' if now else printhours.hold(hours), 'paneless-wait': 'no' if now else 'yes'})
            err = wait(self, lambda: pa.set_job(j.id, **new))
            if err:
                return err
        self.prio, self.hours = prio, hours
        self.win.refresh()
        return ''


# ------------------------------------------------------------------------------------------ one window for each printer
XML = '<node><interface name="org.paneless.PrintQueue"><method name="Present"/></interface></node>'


def _only_one(queue):
    """the session bus connection to answer on, or None when another process shows this printer already"""
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        name = 'org.paneless.PrintQueue.q' + queue.encode().hex()
        if len(name) > 255:
            return True, None
        r = bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'RequestName',
                          GLib.Variant('(su)', (name, 4)), None, 0, 3000, None).unpack()[0]
        if r in (1, 4):
            return True, bus
        bus.call_sync(name, '/q', 'org.paneless.PrintQueue', 'Present', None, None, 0, 3000, None)
        return False, None
    except GLib.Error:                                       # no bus, or the other one does not answer: just open
        return True, None


def show(queue):
    try:
        fax = (cupsipp.printer(queue).get('device-uri') or [''])[0].startswith('panelessfax:')
    except (cupsipp.IppError, cupsipp.Unreachable):
        fax = False
    if fax:                                                  # what waits for the telephone line is in the Fax Queue
        import faxqueue
        return faxqueue.show(queue)
    mine, bus = _only_one(queue)
    if not mine:
        return None
    if queue not in cupsinfo.cups_printers():
        missing(queue)
        return None
    w = QueueWindow(queue)

    def present(*a):
        a[-1].return_value(None)
        gi_time = 0
        try:
            from gi.repository import GdkX11
            gi_time = GdkX11.x11_get_server_time(w.get_window())
        except (ImportError, TypeError, AttributeError):
            pass
        w.present_with_time(gi_time)
    if bus is not None:
        bus.register_object('/q', Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0], present, None, None)
    return w
