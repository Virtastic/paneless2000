"""Synchronization Manager (mobsync.exe, mobsync.dll): Items to Synchronize, the Synchronizing window, Synchronization Settings with Logon/Logoff, On Idle and
Scheduled, the Scheduled Synchronization Wizard. Its only items are the offline files: Outlook Express of Windows 2000 has none here either, and offline Web
pages do not exist on this system. Schedules are timers of the user (schedtasks.py), so they run while the user is logged on."""
import datetime as dt
import os
import re
import sys
import threading
import time
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, Gio, GLib, Gtk, Pango
import ui
import cplbase
import w2kdlg
from checklist import Box, CheckList, Words, plain_list
from cplbase import Sheet
from fileops import msgbox, OK, YES, NO, CANCEL
from w2kdlg import DlgPage, S, add_page, fit_sheet
import engine
import net
import store

X, L = 'mobsyncexe', 'mobsync'
UNIT = 'paneless-sync-'
CLIENT = '/usr/local/bin/paneless-mobsync'


def s(m, n, *v):
    t, it = S(m, n), iter(v)
    return re.sub(r'%(\d!)?(ws|d)!?', lambda _m: str(next(it, '')), t).replace('\\n', '\n').replace('\\r', '')


def label(live):
    """an item as Explorer names the share"""
    return '%s on %s' % (live.s.share, live.s.server)


def items_of(app):
    return sorted(app.live.values(), key=lambda v: (v.s.server.lower(), v.s.share.lower())) if app.store.settings()['enabled'] else []


def itemlist(tv, app, chosen, headers=True, always=True):
    """"Offline Files" and under it the shares, each with a check box. chosen: {id: bool}, changed in place"""
    m = Gtk.ListStore(bool, bool, str, str, str, str)                  # ticked, has a box, icon, name, last updated, id
    plain_list(tv)
    tv.set_model(m)
    for c in tv.get_columns():
        tv.remove_column(c)
    tv.set_headers_visible(headers)
    col = Gtk.TreeViewColumn(S(X, 70, 'Name'))
    col.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
    col.set_fixed_width(230 if headers else 280)
    col.set_resizable(True)
    b = Box(True)

    def tick(_r, path):
        if m[path][1]:
            m[path][0] = chosen[m[path][5]] = not m[path][0]
            tv.on_tick()
    tv.on_tick = lambda: None
    b.connect('toggled', tick)
    col.pack_start(b, False)
    col.set_cell_data_func(b, lambda _c, r, mm, it, _d: (r.set_property('visible', mm[it][1]), r.set_property('active', mm[it][0])))
    from checklist import Picture
    pic = Picture(always)
    col.pack_start(pic, False)
    col.set_cell_data_func(pic, lambda _c, r, mm, it, _d: setattr(r, 'name', mm[it][2]))
    w = Words(always, True)
    col.pack_start(w, True)
    col.add_attribute(w, 'text', 3)
    tv.append_column(col)
    if headers:
        c = Gtk.TreeViewColumn(S(X, 71, 'Last Updated'))
        r = Words(always, False, 17, bar=False)
        c.pack_start(r, True)
        c.add_attribute(r, 'text', 4)
        tv.append_column(c)
    live = items_of(app)
    last = app.store.settings()['last']
    import shellns as ns
    if live:
        m.append([False, False, 'cscui-1200-16', S('cscui', 45), '', ''])
    for v in live:
        m.append([chosen.setdefault(v.s.id, True), True, 'cscui-1205-16', label(v), ns.fmt_date(last.get(v.s.id, 0)), v.s.id])
    if not live:
        m.append([False, False, '', S(X, 11), '', ''])
    tv.connect('key-press-event', lambda t, ev: ev.keyval == Gdk.KEY_space and t.get_cursor()[0] is not None and (tick(None, t.get_cursor()[0]) or True))
    return m


# ------------------------------------------------------------------------------------------ Items to Synchronize
def items(app, chosen=None, parent=None):
    """mobsync 102. -> True when it was used to synchronize"""
    if not ui.only('items'):
        return False
    d = ui._open['items'] = w2kdlg.dialog(parent, X, '102')
    chosen, go = {} if chosen is None else chosen, []
    try:
        d.set_position(Gtk.WindowPosition.CENTER)
        d.set_icon_name('paneless-synchronize')
        p, tv = d.page, d.page.w[1]
        p.hide(1060)                                                        # the grip: the window keeps its size here
        m = itemlist(tv, app, chosen)

        def state(*_):
            p.sensitive(1013, any(r[1] and r[0] for r in m))
            it = tv.get_selection().get_selected()[1]
            p.sensitive(1007, it is not None and m[it][1])
        p.click(1013, lambda: (go.append(1), d.response(Gtk.ResponseType.OK)))
        p.click(1009, lambda: setup(app, d))
        p.click(1010, lambda: d.response(Gtk.ResponseType.CANCEL))
        p.click(1007, lambda: ui.files())                                # the item's own page: for offline files their folder
        tv.on_tick = state
        tv.get_selection().connect('changed', state)
        state()
        ui.run(d, p.w[1013] if p.w[1013].get_sensitive() else p.w[1010])
    finally:
        ui._open.pop('items', None)
        d.destroy()
    if go:
        progress(app, [i for i, on in chosen.items() if on], pinned=None)
    return bool(go)


# ------------------------------------------------------------------------------------------ Synchronizing
class Pin(Gtk.DrawingArea):
    """the drawing pin: pressed in, the window stays open"""

    def __init__(self):
        super().__init__()
        self.on = False
        self.set_can_focus(True)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.KEY_PRESS_MASK)
        self.connect('draw', self._draw)
        self.connect('button-press-event', lambda *_: self.turn())
        self.connect('key-press-event', lambda _w, ev: ev.keyval in (Gdk.KEY_space, Gdk.KEY_Return) and self.turn())
        self.set_tooltip_text('Keep this window open')

    def turn(self):
        self.on = not self.on
        self.queue_draw()
        return True

    def _draw(self, w, cr):
        import cairo
        sf = cplbase.scale_factor()
        pb = cplbase.pixbuf(X + '-2059', 'img', sf)
        if self.on:
            cplbase.edge(cr, 0, 0, 24, 22, 'sunken')
        if pb:
            pb = pb.add_alpha(True, 255, 0, 255)
            cr.rectangle(4, 3, 16, 16)
            cr.clip()
            cr.set_source_surface(Gdk.cairo_surface_create_from_pixbuf(pb, sf, None), 4 - (0 if self.on else 16), 3)
            cr.get_source().set_filter(cairo.FILTER_NEAREST)
            cr.paint()
        return True


class Progress:
    """mobsync 101. The work is done in a thread; this only shows it"""

    def __init__(self, app, ids, only, logoff=False, after=None, pinned=False):
        self.app, self.ids, self.only, self.logoff, self.after = app, ids, only, logoff, after
        self.halt, self.skipped, self.now, self.dirty, self.finished = False, set(), {}, True, False
        self.results, self.bad = [], 0
        made = {}

        def make(c):
            b = Gtk.Button.new_with_mnemonic(w2kdlg.mnemonic(c.text))
            b.get_style_context().add_class('paneless-button')
            made[c.id] = b
            return b

        def tabs(c):
            nb = Gtk.Notebook()
            for n in (3, 4):
                nb.append_page(Gtk.Box(), Gtk.Label(label=S(X, n)))
            nb.connect_after('switch-page', lambda _n, _p, i: self.tab(i))
            return nb
        d = self.d = w2kdlg.dialog(None, X, '101', custom={1054: make, 1053: make, 1011: tabs, 2061: lambda c: Pin()})
        d.set_position(Gtk.WindowPosition.CENTER)
        d.set_icon_name('paneless-synchronize')
        p = self.p = d.page
        for c in (1015, 1024, 1054, 1017):                                   # they lie on the tabs
            o = p.outer[c]
            r = o._w2k_rect
            Gtk.Fixed.remove(p, o)
            p.put(o, r[0], r[1])
        p.hide(1026)
        p.hide(1025)                                                         # an .avi of its own
        p.hide(1053)                                                         # as in the template: Setup is in Items to Synchronize
        x, y, _w, _h = p.outer[2061]._w2k_rect
        p.move_ctrl(2061, x=x - 6, y=y, w=24, h=22)
        p.w[1031].set_ellipsize(Pango.EllipsizeMode.END)
        for c in (1055, 1019, 1020):
            p.w[c].set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        pic = cplbase.image('mobsyncexe-132-32', 'ico')
        p.put(pic, 14, 10)
        pic._w2k_rect = (14, 10, 32, 32)
        p.w[1031].set_margin_top(8)
        # Progress
        self.m = Gtk.ListStore(str, str, str, str, str)
        tv = self.tv = p.w[1015]
        plain_list(tv)
        tv.set_model(self.m)
        for c in tv.get_columns():
            tv.remove_column(c)
        tv.set_headers_visible(True)
        from checklist import Picture
        for i, (n, w) in enumerate(((73, 150), (74, 90), (72, 180))):
            c = Gtk.TreeViewColumn(S(X, n))
            c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            c.set_fixed_width(w)
            c.set_resizable(True)
            if i == 0:
                pr = Picture(True)
                c.pack_start(pr, False)
                c.set_cell_data_func(pr, lambda _c, r, mm, it, _d: setattr(r, 'name', mm[it][3]))
            r = Words(True, i == 0, 17, bar=i == 0)
            c.pack_start(r, True)
            c.add_attribute(r, 'text', i)
            tv.append_column(c)
        for i in ids:
            self.m.append([label(app.live[i]), S(X, 52), '', 'cscui-1205-16', i])
        tv.get_selection().connect('changed', lambda *_: self.state())
        # Results
        rv = self.rv = p.w[1024]
        self.rm = Gtk.ListStore(str, str)
        rv.set_model(self.rm)
        for c in rv.get_columns():
            rv.remove_column(c)
        c = Gtk.TreeViewColumn()
        pr, tr = Picture(True), Gtk.CellRendererText(wrap_width=w2kdlg.mx(288) - 60, wrap_mode=Pango.WrapMode.WORD_CHAR, yalign=0)
        c.pack_start(pr, False)
        c.set_cell_data_func(pr, lambda _c, r, mm, it, _d: setattr(r, 'name', mm[it][0]))
        c.pack_start(tr, True)
        c.add_attribute(tr, 'text', 1)
        rv.append_column(c)
        p.click(1003, self.details)
        p.click(1022, self.stop)
        made[1054].connect('clicked', lambda *_: self.skip())
        self.full = True
        p.w[1022].set_label(w2kdlg.mnemonic(S(X, 40)))
        p.w[1031].set_text('')
        p.w[1019].set_text(s(X, 6))
        d.connect('response', lambda *_: self.stop() if not self.finished else self.close())
        d.connect('delete-event', lambda *_: True)
        self.asker = ui.Asker(lambda: self.d, 120 if logoff else 0)
        ui.front(d)
        d.show_all()
        if app.quiet_details:
            self.details()
        self.tab(0)
        self.state()
        p.w[1022].grab_focus()
        ui._open['progress'] = d
        app.windows += 1
        self.timer = GLib.timeout_add(120, self.show)
        threading.Thread(target=self.work, daemon=True).start()

    # ---- in the thread
    def connect_to(self, share):
        if self.logoff:
            return 'Logon failure: unknown user name or bad password.'
        return ui.connect(self.app, share, lambda: self.d)

    def work(self):
        try:
            self.app.synchronize(self.ids, self.asker, self.tell, self.note, lambda: self.halt or self.app.ending, self.only,
                                 self.connect_to, True, lambda sid: sid in self.skipped)
        except engine.Stop:
            pass
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.results.append(('error', '', str(e)))
            self.bad = 2
        GLib.idle_add(self.done)

    def tell(self, sid, i, n, text):
        self.now[sid] = [53, i, n, text]
        self.cur, self.dirty = sid, True

    def note(self, sid, res):
        if res is None:
            self.now[sid] = [51, 0, 0, '']
        else:
            err = res.away or any(m[0] == 'error' for m in res.messages)
            self.now[sid] = [55 if err else 54, 1, 1, '']
            self.bad = max(self.bad, 2 if err else 1 if any(m[0] == 'warning' for m in res.messages) or res.left else 0)
            self.results += [(level, label(self.app.live[sid]) if sid in self.app.live else '', text) for level, rel, text in res.messages]
        self.dirty = True

    # ---- in the window
    def show(self):
        if not self.dirty:
            return True
        self.dirty = False
        done = sum(1 for v in self.now.values() if v[0] in (51, 54, 55))
        for r in self.m:
            v = self.now.get(r[4])
            if v:
                r[1] = S(X, v[0])
                r[2] = '%d of %d' % (v[1], v[2]) if v[0] == 53 and v[2] else ''
        cur = self.now.get(getattr(self, 'cur', None))
        if cur and cur[0] == 53:
            self.p.w[1031].set_text(s(X, 63, label(self.app.live[self.cur])) if self.cur in self.app.live else '')
            self.p.w[1055].set_text(cur[3].replace('/', '\\'))
            self.p.w[1000].set_fraction(min(1, (done + (cur[1] / cur[2] if cur[2] else 0)) / max(1, len(self.ids))))
        self.p.w[1020].set_text(s(X, 15, done, len(self.ids)))
        self.state()
        return True

    def state(self):
        it = self.tv.get_selection().get_selected()[1]
        v = self.now.get(self.m[it][4]) if it is not None else None
        self.p.w[1054].set_sensitive(not self.finished and it is not None and (v is None or v[0] == 53) and self.m[it][4] not in self.skipped)

    def tab(self, i):
        self.page = i
        for c, on in ((1015, i == 0), (1054, i == 0), (1017, i == 0), (1024, i == 1)):
            self.p.outer[c].set_no_show_all(True)
            self.p.outer[c].set_visible(on and self.full)
            if on and self.full:
                self.p.w[c].show()

    def details(self):
        self.full = not self.full
        p = self.p
        p.w[1003].set_label(w2kdlg.mnemonic(S(X, 1 if self.full else 2)))
        for c in (1011, 2061, 1004):
            p.outer[c].set_visible(self.full)
        self.tab(self.p.w[1011].get_current_page())
        p.dh = 219 if self.full else 76
        p.set_size_request(w2kdlg.mx(p.dw), w2kdlg.my(p.dh))
        p.queue_resize()
        self.d.resize(1, 1)

    def skip(self):
        it = self.tv.get_selection().get_selected()[1]
        if it is not None:
            self.skipped.add(self.m[it][4])
            self.p.w[1031].set_text(s(X, 61, self.m[it][0]))
            self.state()

    def stop(self):
        if self.finished:
            return self.close()
        self.halt = True
        self.p.w[1022].set_sensitive(False)
        self.p.w[1031].set_text(S(X, 50))

    def done(self):
        self.finished = True
        self.dirty = True
        self.show()
        GLib.source_remove(self.timer)
        p = self.p
        p.w[1022].set_label(w2kdlg.mnemonic(S(X, 41)))
        p.w[1022].set_sensitive(True)
        p.w[1031].set_text(S(X, 50) if self.halt else s(X, 7) if not self.bad else s(X, 8 if self.bad == 2 else 9))
        p.w[1055].set_text('')
        p.w[1019].set_text(S(X, 5))
        self.d.set_title(S(X, 5))
        if not self.halt:
            p.w[1000].set_fraction(1)
        for level, name, text in self.results:
            self.rm.append([{'error': 'mobsyncexe-2052-16', 'warning': 'mobsyncexe-2051-16'}.get(level, 'mobsyncexe-2050-16'), (name + ': ' if name else '') + text])
        if not self.results:
            self.rm.append(['mobsyncexe-2050-16', S(X, 13)])
        self.state()
        self.app.show_icon()
        if self.halt or not self.bad and not p.w[2061].on:
            self.close()
            return False
        if self.bad:
            if not self.full:
                self.details()
            p.w[1011].set_current_page(1)
            p.w[1022].grab_focus()
        if self.logoff:
            GLib.timeout_add_seconds(30, lambda: self.close() or False)      # nobody may be there to press Close
        return False

    def close(self):
        if self.d is None:
            return
        d, self.d = self.d, None
        ui._open.pop('progress', None)
        self.app.windows -= 1
        d.destroy()
        if self.after:
            self.after('stopped' if self.halt else 'errors' if self.bad else 'ok')


def progress(app, ids, only=None, logoff=False, after=None, pinned=None):
    ids = [i for i in ids if i in app.live]
    if not ids:
        if after:
            after('nothing')
        return None
    if ui._open.get('progress'):
        ui._open['progress'].present()
        if not logoff:
            g = Gtk.grab_get_current()                                      # over the question that is open now, or nobody could answer either of them
            g = g.get_toplevel() if g else ui._open['progress']
            msgbox(g if isinstance(g, Gtk.Window) else ui._open['progress'], ui.s(45), ui.s(4193), 'dialog-information')
        if after:
            after('busy')
        return None
    return Progress(app, ids, only, logoff, after)


# ------------------------------------------------------------------------------------------ when: logon, logoff, idle, schedule
def links():
    """"LAN Connection" and what the user can dial"""
    out = [store.LAN]
    try:
        import subprocess
        t = subprocess.run(['nmcli', '-t', '-f', 'NAME,TYPE,ACTIVE', 'connection', 'show'], capture_output=True, text=True, timeout=3, stdin=subprocess.DEVNULL).stdout
        for l in t.splitlines():
            m = re.match(r'(.*):(vpn|wireguard|pppoe|gsm|cdma|adsl|bluetooth):(yes|no)$', l)
            if m:
                out.append(m[1].replace('\\:', ':'))
                if m[3] == 'yes':
                    links.active = out[-1]
    except (OSError, subprocess.SubprocessError):
        pass
    return out


def active(app):
    """the settings of the connection in use: a dialled one that has settings of its own, else the LAN's"""
    links.active = None
    links()
    return app.store.link(links.active if links.active in app.store.settings()['links'] else store.LAN)


def run_for(app, why, names, reply):
    """from paneless-mobsync and from logging off. reply('...') when it is over"""
    c = app.store.settings()
    if not c['enabled'] or not app.live:
        return reply('nothing')
    if why == 'logoff':
        k = active(app)
        ids = list(app.live) if c['at_logoff'] else [i for i in app.live if k['logoff'] and i not in k['skip']]
        ask = k['ask'] and k['logoff'] and not c['at_logoff']
    elif why == 'schedule':
        spec = next((x.spec for x in schedules() if x.unit == (names or [''])[0]), None)
        if spec is None:
            return reply('nothing')
        skip = spec['comments'].split(' ') if spec['comments'] else []
        ids, ask = [i for i in app.live if i not in skip], False
    else:
        k = active(app)
        ids, ask = [i for i in app.live if i not in (k['skip'] if why == 'logon' else k['idle_skip'])], k['ask'] and why == 'logon'
    if not ids:
        return reply('nothing')

    def there(s):
        if not net.answers(s.uri, 1.5, 1):
            return False
        # nobody is asked for a password while logging off, or when nobody sits at the computer
        return why not in ('logoff', 'idle') or net.mount(s.uri, bool(s.guest), 4) or why == 'logoff' and s.changes() > 0

    def look():
        """a server that is not there is left out at once: neither logging on nor off waits for it"""
        yes, ts = [], []
        for i in ids:
            t = threading.Thread(target=lambda i=i: there(app.live[i].s) and yes.append(i), daemon=True)
            t.start()
            ts.append(t)
        for t in ts:
            t.join(6)
        GLib.idle_add(go, [i for i in ids if i in yes])

    def go(good):
        if not good:
            reply('nothing')
        elif ask:
            chosen = {i: i in good for i in ids}
            if not items(app, chosen):
                reply('nothing')
            else:
                reply('ok')
        else:
            app.quiet_details = True
            progress(app, good, None, why == 'logoff', reply)
            app.quiet_details = False
        return False
    threading.Thread(target=look, daemon=True).start()


def start(app):
    """called once: logon, then a look every minute whether the computer is idle"""
    app.quiet_details = False
    state = {'since': 0}

    def logon():
        if active(app)['logon']:
            run_for(app, 'logon', [], lambda _t: None)
        return False

    def idle():
        k = active_cached()
        if not k['idle'] or not app.live:
            return True
        c = app.store.settings()['idle']
        sys.path.append('/usr/lib/paneless') if '/usr/lib/paneless' not in sys.path else None
        import schedtasks
        t = schedtasks.idle_seconds() or 0
        if t < 60 * c['after']:
            state['since'] = 0
            return True
        if state['since'] and not (c['again'] and time.monotonic() - state['since'] >= 60 * c['every']):
            return True
        if c['not_on_battery'] and schedtasks.on_battery() or ui._open.get('progress'):
            return True
        state['since'] = time.monotonic()
        run_for(app, 'idle', [], lambda _t: None)
        return True

    def active_cached():
        """nmcli only when an idle schedule exists at all"""
        ls = app.store.settings()['links']
        return active(app) if any(isinstance(v, dict) and v.get('idle') for v in ls.values()) else store.LINK
    if getattr(app, 'logon', False) and app.live:
        GLib.timeout_add_seconds(8, logon)                                    # the desktop first
    GLib.timeout_add_seconds(60, idle)


# ------------------------------------------------------------------------------------------ Synchronization Settings
def combo(p, cid, names, cur=0):
    """ComboBoxEx32: a drop-down list with a picture"""
    p.w[cid].remove_all()
    for n in names:
        p.w[cid].append_text(n)
    p.w[cid].set_active(cur)


def setup(app, parent=None):
    if not ui.only('setup'):
        return
    names = links()
    cfg = {n: app.store.link(n) for n in names}
    idle = dict(app.store.settings()['idle'])
    before = repr((cfg, idle))
    kw = {}

    def combos(c):
        from w2kdlg import list_only
        b = Gtk.ComboBoxText.new_with_entry()
        list_only(b)
        e = b.get_child()
        e.set_editable(False)
        e.set_width_chars(1)
        e.get_style_context().add_class('w2k-droplist')
        w2kdlg.light_up(b, e)
        b._fixed_h = w2kdlg.COMBO_H
        return b
    sheet = Sheet(S(L, 3024), 'paneless-synchronize', main=False, parent=parent, apply_cb=lambda: save())
    ui._open['setup'] = sheet
    pages, cur = {}, {}

    def fill(p, kind):
        k = cfg[names[p.w[4001].get_active()]]
        key = 'skip' if kind == 'log' else 'idle_skip'
        chosen = cur[kind] = {i: i not in k[key] for i in app.live}
        p.quiet = True
        itemlist(p.w[4002], app, chosen, headers=False)

        def ticked():
            k[key] = [i for i, on in chosen.items() if not on]
            sheet.changed()
        p.w[4002].on_tick = ticked
        for c, name in ({4003: 'logon', 4004: 'logoff', 4006: 'ask'} if kind == 'log' else {4062: 'idle'}).items():
            p.check(c, k[name])
        p.quiet = False
        state()

    def toggled(p, c, name):
        if not p.quiet:
            cfg[names[p.w[4001].get_active()]][name] = p.check(c)
            sheet.changed()
            state()

    def state():
        a, b = pages.get('log'), pages.get('idle')
        if a:
            a.sensitive(4006, a.check(4003) or a.check(4004))
        if b:
            b.sensitive(4063, b.check(4062))
    for kind, dlg, title, checks in (('log', 3105, 3021, {4003: 'logon', 4004: 'logoff', 4006: 'ask'}), ('idle', 3143, 3022, {4062: 'idle'})):
        p = pages[kind] = DlgPage(L, str(dlg), custom={4001: combos})
        p.quiet = True
        combo(p, 4001, names)
        fill(p, kind)
        p.w[4001].connect('changed', lambda _w, p=p, kind=kind: fill(p, kind))
        for c, name in checks.items():
            p.w[c].connect('toggled', lambda _w, p=p, c=c, name=name: toggled(p, c, name))
        add_page(sheet, p, S(L, title))
    pages['idle'].click(4063, lambda: idle_box())
    state()

    def idle_box():
        d = w2kdlg.dialog(sheet, L, '3144')
        p = d.page
        for ud, e, key in ((4065, 4073, 'after'), (4070, 4075, 'every')):
            p.updown(ud, e, 1, 999)
            p.text(e, str(idle[key]))
        p.check(4067, idle['again'])
        p.check(4072, idle['not_on_battery'])

        def on(*_):
            for c in (4075, 4070, 3151):
                p.sensitive(c, p.check(4067))
        p.w[4067].connect('toggled', on)
        on()
        if ui.run(d, p.w[4073]):
            num = lambda c, v: max(1, min(999, int(p.text(c)))) if p.text(c).strip().isdigit() else v
            idle.update(after=num(4073, idle['after']), every=num(4075, idle['every']), again=p.check(4067), not_on_battery=p.check(4072))
            sheet.changed()
        d.destroy()

    q = DlgPage(L, '3106')
    add_page(sheet, q, S(L, 3023))
    tv = q.w[4007]
    rows = []

    def load(select=0):
        rows[:] = schedules()
        cl = CheckList([(False, x.name, 'mobsync-3118-16') for x in rows], None, view=tv, always=True)
        cl.box.set_property('visible', False)
        tv.get_column(0).queue_resize()
        if rows:
            tv.get_selection().select_path(min(select, len(rows) - 1))
        some()

    def one():
        m, it = tv.get_selection().get_selected()
        return rows[m.get_path(it)[0]] if it is not None and rows else None

    def some(*_):
        q.sensitive(4010, one() is not None)
        q.sensitive(4009, one() is not None)

    def add():
        if schedule_wizard(app, sheet):
            load(99)

    def edit():
        t = one()
        if t:
            schedule_sheet(app, sheet, t, load)

    def remove():
        t = one()
        if t and msgbox(sheet, S(L, 4600), s(L, 4601, t.name), 'dialog-question', (YES, NO), NO) == YES:
            tasks().delete(t)
            load()
    q.click(4008, add)
    q.click(4009, edit)
    q.click(4010, remove)
    tv.get_selection().connect('changed', some)
    tv.connect('row-activated', lambda *_: edit())
    load()

    def save():
        if repr((cfg, idle)) != before:
            for n, k in cfg.items():
                if k != store.LINK or n in app.store.settings()['links']:
                    app.store.set_link(n, **k)
            app.store.save(idle=idle)
    fit_sheet(sheet)
    app.windows += 1

    def gone(*_):
        ui._open.pop('setup', None)
        app.windows -= 1
    sheet.connect('destroy', gone)
    ui.front(sheet)
    sheet.show_all()


# ------------------------------------------------------------------------------------------ schedules
def tasks():
    if '/usr/lib/paneless' not in sys.path:
        sys.path.append('/usr/lib/paneless')
    import schedtasks
    return schedtasks


def schedules():
    """[Task]; which items are left out stands in the comments of a task"""
    st, out = tasks(), []
    try:
        names = sorted(n[:-6] for n in os.listdir(st.UNITS) if n.startswith(UNIT) and n.endswith('.timer'))
    except OSError:
        names = []
    for n in names:
        spec = st.spec_of(os.path.join(st.UNITS, n + '.timer'))
        if spec:
            t = st.Task()
            t.unit, t.name, t.spec, t.path, t.last = n, spec['name'], spec, os.path.join(st.UNITS, n + '.timer'), st.history(n).get('last', 0)
            out.append(t)
    return sorted(out, key=lambda t: t.name.casefold())


def save_schedule(name, spec, chosen, unit=None):
    st = tasks()
    if not unit:
        n = 1
        while os.path.exists(os.path.join(st.UNITS, UNIT + '%d.timer' % n)):
            n += 1
        unit = UNIT + '%d' % n
    spec = dict(spec, name=name, run='%s /schedule %s' % (CLIENT, unit), comments=' '.join(i for i, on in chosen.items() if not on), creator=GLib.get_user_name(), ac_only=False)
    return st.save(spec, unit)[1]


def name_problem(name, unit=None):
    if not name.strip() or any(c in tasks().BAD_NAME for c in name):
        return S(L, 3040)
    if any(t.name.casefold() == name.strip().casefold() and t.unit != unit for t in schedules()):
        return S(L, 3047)
    return ''


def name_line(c, icon):
    """a list of one line without frame and scroll bar (the template's style): the schedule's picture and name"""
    b = Gtk.Box(spacing=2)
    if icon:
        b.pack_start(cplbase.win_icon(icon, 16), False, False, 0)
    b.name = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END)
    b.pack_start(b.name, True, True, 0)
    b._fixed_h = 17
    return b


def schedule_wizard(app, parent):
    from taskui import DateField, TimeField
    from w2kdlg import list_only
    today, chosen = dt.date.today(), {i: False for i in app.live}

    class W(ui.Wiz):
        def custom(self, n):
            if n == 3113:
                return {4043: lambda c: TimeField(c.px()[2], time.strftime('%H:%M')), 4034: lambda c: DateField(c.px()[2], today)}
            if n == 3104:
                def cb(c):
                    b = Gtk.ComboBoxText.new_with_entry()
                    list_only(b)
                    b.get_child().set_editable(False)
                    b.get_child().set_width_chars(1)
                    b.get_child().get_style_context().add_class('w2k-droplist')
                    b._fixed_h = w2kdlg.COMBO_H
                    return b
                return {4015: cb}
            if n == 3111:
                return {4083: lambda c: name_line(c, 'mobsync-3118')}
            return None

        def leave(self, i):
            if i == 1 and not any(chosen.values()):
                msgbox(self, S(L, 3011), S(L, 3019), 'dialog-warning')
                return False
            if i == 3:
                e = name_problem(self.ps[3].text(4014))
                if e:
                    msgbox(self, S(L, 3011), e, 'dialog-warning')
                    return False
            return True

        def enter(self, i):
            if i == 4:
                p = self.ps[4]
                p.w[4048].set_text(tasks().text(self.spec()))
                p.w[4083].name.set_text(self.ps[3].text(4014).strip())

        def spec(self):
            p = self.ps[2]
            every = int(p.text(4045)) if p.text(4045).strip().isdigit() else 1
            return dict(tasks().DEFAULTS, kind='daily', time=p.w[4043].get(), start=p.w[4034].get().isoformat(), weekdays=p.check(4038),
                        every=max(1, min(99, every)) if p.check(4040) else 1)
    d = W('Scheduled Synchronization Wizard', L, (3116, 3104, 3113, 3108, 3111), 'mobsync-3112', parent)
    a, b, c, n, e = d.ps
    ui.headline(a.w[4054])
    combo(b, 4015, links())
    itemlist(b.w[4016], app, chosen, headers=False)
    b.sensitive(4050, False)                                                  # a LAN needs no dialling, and what is dialled asks for its password
    c.check(4036, True)
    c.updown(4044, 4045, 1, 99)
    c.text(4045, '1')

    def every(*_):
        for i in (4045, 4044, 4046):
            c.sensitive(i, c.check(4040))
    c.w[4040].connect('toggled', every)
    every()
    k, name = 1, S(L, 4602)
    while name_problem(name):
        k += 1
        name = '%s %d' % (S(L, 4602), k)
    n.text(4014, name)
    ok = d.ask()
    if ok:
        err = save_schedule(n.text(4014).strip(), d.spec(), chosen)
        if err:
            msgbox(d, S(L, 3011), S(L, 3049) + '\n\n' + err, 'dialog-error')
    d.destroy()
    return ok


def schedule_sheet(app, parent, t, after):
    """Edit...: General, Schedule, Synchronization Items"""
    import taskui
    st = tasks()

    class T(taskui.TaskSheet):
        def __init__(self):
            Sheet.__init__(self, t.name, 'paneless-synchronize', apply_cb=self.store, main=False, parent=parent)
            self.t, self.s, self.quiet = t, dict(t.spec), True
            p = self.p = add_page(self, DlgPage(L, '4076', custom={4083: lambda c: name_line(c, None)}))
            p.w[4083].name.set_text(t.name)
            f = lambda x: (st.fdate(x), st.ftime(x))
            p.text(4080, s(L, 3041, st.text(t.spec)))
            p.text(4081, s(L, 3042, *f(dt.datetime.fromtimestamp(t.last))) if t.last else S(L, 3044))
            nx = st.next_run(t.spec)
            p.text(4082, s(L, 3043, *f(nx)) if nx else S(L, 3050))
            p.text(1072, t.name)
            self.ts, self.cur = st.triggers(self.s), 0
            for x in self.ts:
                if x['kind'] == 'daily' and x['weekdays']:
                    x.update(kind='weekly', weekdays=False, every=1, days=[0, 1, 2, 3, 4])
            self._schedule()
            skip = t.spec['comments'].split(' ') if t.spec['comments'] else []
            self.chosen = {i: i not in skip for i in app.live}
            from w2kdlg import list_only

            def cb(c):
                b = Gtk.ComboBoxText.new_with_entry()
                list_only(b)
                b.get_child().set_editable(False)
                b.get_child().set_width_chars(1)
                b._fixed_h = w2kdlg.COMBO_H
                return b
            q = self.items = add_page(self, DlgPage(L, '3109', custom={4015: cb}))
            combo(q, 4015, links())
            itemlist(q.w[4016], app, self.chosen, headers=False)
            q.w[4016].on_tick = self.changed
            q.sensitive(4050, False)
            self.quiet = False
            fit_sheet(self)
            ui.front(self)
            self.show_all()
            self._multiple()
            p.watch(self._edit)
            self.load()

        def spec(self):
            d = dict(self.s)
            d.update(self.ts[0], more=self.ts[1:])
            return d

        def problem(self, d):
            for x in st.triggers(d):
                if x['kind'] == 'weekly' and not x['days']:
                    return 'Invalid weekly task. Ensure one or more days are checked'
            return S(L, 3019) if not any(self.chosen.values()) else name_problem(self.p.text(1072), t.unit)

        def store(self):
            self.take()
            d = self.spec()
            err = self.problem(d) or save_schedule(self.p.text(1072).strip(), d, self.chosen, t.unit)
            if err:
                msgbox(self, S(L, 3011), err, 'dialog-warning')
                return False
            self.s = d
            after()
            return True
    T()
