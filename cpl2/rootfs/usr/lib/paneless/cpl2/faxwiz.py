"""The Send Fax Wizard on its original pages (faxui.dll 1000 to 1005), with the box of the first run (1007) and that for an address with two
fax numbers (1006).

  paneless-cpl2 faxsend              a cover page only (Start menu > Send Cover Page Fax)
  paneless-cpl2 faxsend --printed    the document that was printed to the Fax printer; the Fax Service has kept it

Nothing is sent before Finish is clicked.  Every recipient becomes a fax of its own, with its own cover page."""
import datetime
import os
import re
import tempfile
import time

import cairo
import faxcore
import paneless_a11y as a11y
import faxcov
import tapi
import tapirules
import paneless_region as region
from cplbase import Gtk, Gdk, GLib, cpl, message, spawn, pixbuf, paint
from tapirules import row_of, table
from w2kdlg import DlgPage, S, UpDown, dialog
from wizard97 import W, H, Wizard, PICTURES, _area, _white, text as label


def T(n, *a):
    s = S('faxui', n)
    for v in a:
        s = s.replace('%s', str(v), 1)
    return s


class TimeField(Gtk.Fixed):
    """the time control of the CD's templates: hours and minutes in the user's own way, the arrows change what the caret stands in"""

    def __init__(self, c):
        super().__init__()
        x, y, w, h = c.px()
        self.e = Gtk.Entry()
        self.e.set_width_chars(1)
        self.e.set_size_request(w, h)
        self.put(self.e, 0, 0)
        up = UpDown(self.step, picker=True)
        up.set_size_request(16, h - 4)
        self.put(up, w - 18, 2)
        self.t = 0
        self.e.connect('focus-out-event', lambda *_: self.take() or False)
        self.e.connect('key-press-event', self.key)
        self.e.connect('focus-in-event', lambda *_: GLib.idle_add(lambda: self.mark(0)) and False)
        self.e.connect('button-release-event', lambda *_: self.mark(self.part()))
        self.changed = lambda: None
        self.connect('map', lambda *_: a11y.name(self.e, a11y.accessible_label(self) or a11y.accessible_name(self).rstrip(':') or 'Time'))
        self.set(0)

    def set(self, minutes):
        self.t = minutes % 1440
        self.e.set_text(self.words(self.t))

    @staticmethod
    def words(m):
        try:
            return region.clock(datetime.datetime.now().replace(hour=m // 60, minute=m % 60, second=0).timestamp(), False)
        except Exception:                                         # noqa: BLE001
            return '%d:%02d %s' % (m // 60 % 12 or 12, m % 60, 'AM' if m < 720 else 'PM')

    def get(self):
        self.take()
        return self.t

    def take(self):
        m = re.match(r'\s*(\d{1,2})\s*\D?\s*(\d{2})?\D*?([AaPp])?[Mm.]*\s*$', self.e.get_text())
        if m and int(m.group(1)) < 24 and int(m.group(2) or 0) < 60:
            h = int(m.group(1))
            if m.group(3):
                h = h % 12 + (12 if m.group(3).upper() == 'P' else 0)
            self.t = h * 60 + int(m.group(2) or 0)
        if self.e.get_text() != self.words(self.t):
            self.e.set_text(self.words(self.t))

    def parts(self):
        return [m.span() for m in re.finditer(r'\d+|[^\W\d]+\.?[^\W\d]*\.?', self.e.get_text())]

    def part(self):
        """which of hours, minutes and AM or PM the caret stands in"""
        a, sel = self.e.get_position(), self.e.get_selection_bounds()
        a = sel[0] if sel else a
        return next((i for i, (_b, e) in enumerate(self.parts()) if a <= e), 0)

    def mark(self, i):
        p = self.parts()
        if p:
            self.e.select_region(*p[max(0, min(i, len(p) - 1))])
        return False

    def step(self, d):
        i = self.part()
        self.take()
        self.set(self.t + d * (60, 1, 720)[min(i, 2)])
        self.e.grab_focus_without_selecting()
        self.mark(i)
        self.changed()

    def key(self, _w, ev):
        d = {Gdk.KEY_Up: 1, Gdk.KEY_Down: -1}.get(ev.keyval)
        side = {Gdk.KEY_Left: -1, Gdk.KEY_Right: 1}.get(ev.keyval)
        if d:
            self.step(d)
            return True
        if side:
            self.mark(self.part() + side)
            return True
        GLib.idle_add(lambda: self.changed() and False)
        return False


def grey(w, on):
    w.set_sensitive(on)


def art(_cr, _c):
    pass


PICTURES[art] = 'faxui-1004'


def first_run(parent=None):
    """the box of the first time: edit the user information now?"""
    d = faxcore.load()
    if d.get('asked') or d['user']:
        return
    b = dialog(parent, 'faxui', '1007', buttons=())
    b.page.show_all()
    b.page.check(1900, True)
    b.set_position(Gtk.WindowPosition.CENTER)
    r = b.run()
    now = b.page.check(1900)
    b.destroy()
    if r != Gtk.ResponseType.OK:
        return
    d['asked'] = True
    faxcore.save(d)
    if now:
        import subprocess
        p = subprocess.Popen(['paneless-cpl2', 'fax'])
        while p.poll() is None:
            while Gtk.events_pending():
                Gtk.main_iteration_do(False)
            GLib.usleep(30000)


class AddressBook:
    """choose from the Address Book (its own window, Outlook Express's, is for changing the entries): those with a fax number"""

    def __init__(self, parent):
        self.d = Gtk.Dialog(title='Address Book', transient_for=parent, modal=True)
        self.d.get_style_context().add_class('w97-face')
        self.d.set_resizable(False)
        f = Gtk.Fixed()
        f.set_size_request(420, 290)
        self.d.get_content_area().pack_start(f, False, False, 0)
        l = Gtk.Label(label='Select one or more recipients who have a fax number:', xalign=0)
        f.put(l, 11, 10)
        self.tv = Gtk.TreeView()
        self.rows = [c for c in faxcore.book() if c[1] or c[2]]
        table(self.tv, [('Name', 170), ('Business Fax', 110), ('Home Fax', 100)], [(c, c[0], c[1], c[2]) for c in self.rows])
        self.tv.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
        from cplbase import sunken
        sw = sunken(self.tv)
        sw.set_size_request(398, 205)
        f.put(sw, 11, 30)
        from wizard97 import sized
        ok = sized('OK', lambda: self.d.response(Gtk.ResponseType.OK))
        ok.set_can_default(True)
        f.put(ok, 253, 252)
        f.put(sized('Cancel', lambda: self.d.response(Gtk.ResponseType.CANCEL)), 334, 252)
        f.put(sized('_Address Book', lambda: spawn(['paneless-outlook-express', '-addressbook']), 95), 11, 252)
        self.tv.connect('row-activated', lambda *_: self.d.response(Gtk.ResponseType.OK))
        self.d.get_action_area().set_no_show_all(True)
        self.d.get_action_area().hide()
        self.d.show_all()
        ok.grab_default()

    def ask(self):
        r = self.d.run()
        m, paths = self.tv.get_selection().get_selected_rows()
        out = [m[p][0] for p in paths] if r == Gtk.ResponseType.OK else []
        self.d.destroy()
        return out


class SendFax(Wizard):
    icon_name, art, big = 'paneless-faxsend', staticmethod(art), staticmethod(art)
    close_button = True
    choice = None                                                 # business or home, 'always'

    def __init__(self, document=None, title='', printer=''):
        self.title = T(253)
        self.document, self.doc_name = document, title
        self.pages_in = faxcore.pages_of(document) if document else 0
        self.prefs = faxcore.load()
        self.own = self.prefs.get('printers', {}).get(printer or (faxcore.printers() + [''])[0], {})      # that printer's Printing Preferences
        self.loc = None
        super().__init__()
        self.set_title(T(253))

    # ---- pages
    def put_page(self, host, n, skip=(), white=False, custom=None, y=71):
        p = DlgPage('faxui', n, skip=skip, custom=custom)
        if white:
            p.get_style_context().add_class('w97-white')
        host.put(p, 11 if not white else 10, y)
        return p

    def heading(self, name):
        """a first or last page: the picture at the left, the rest white"""
        from wizard97 import PPage
        p = PPage()
        p.get_style_context().add_class('w97-page')
        p.put(_area(W, H, _white), 0, 0)

        def mark(_w, cr):
            paint(cr, 'faxui-1004', 0, 0)
            return True
        p.put(_area(164, H, mark), 0, 0)
        self.stack.add_named(p, name)
        return p

    def inner(self, name, a, b):
        from wizard97 import PPage
        from w2kdlg import Etched
        p = PPage()
        p.get_style_context().add_class('w97-page')

        def head(_w, cr):
            paint(cr, 'faxui-1006', 0, 0)
            return True
        p.put(_area(W, 58, _white), 0, 0)
        p.put(label(T(a), bold=True), 22, 10)
        p.put(label(T(b), 380), 44, 25)
        p.put(_area(49, 49, head), W - 54, 5)
        e = Etched('horz')
        e.set_size_request(W, 2)
        p.put(e, 0, 58)
        self.stack.add_named(p, name)
        return p

    def pages(self):
        big = '<span font_family="PANELESS Verdana 16,Verdana" weight="bold" size="12288" line_height="18432">%s</span>'
        w = self.heading('welcome')
        w0 = self.put_page(w, '1000', skip=(1302,), white=True, y=6)
        w.at(label('', 300, markup=big % 'Welcome to the\nSend Fax Wizard'), 193, 13)
        if self.document:
            for c in (1304, 1305):
                w0.hide(c)
        r = self.p1 = self.put_page(self.inner('to', 283, 284), '1001')
        table(r.w[1319], [(T(272), 170), (T(273), 140)])
        r.click(1312, self.book)
        r.click(1317, self.add_row)
        r.click(1318, self.drop_row)
        r.click(1322, self.rules)
        r.w[1319].get_selection().connect('changed', lambda *_: r.sensitive(1318, row_of(r.w[1319]) is not None))
        r.w[1323].connect('toggled', self.dialing)
        for c in (1311, 1314, 1315):
            r.w[c].connect('changed', self.typed)
        tapirules.country_list(r, 1313, tapi.home_country())
        self.fill_locations()
        c = self.p2 = self.put_page(self.inner('cover', *((245, 246) if self.document else (243, 244))), '1002')
        c.hide(1406 if self.document else 1400)
        self.covers = faxcore.covers()
        c.combo(1401, [(str(i), n + T(275 if common else 276)) for i, (n, _p, common) in enumerate(self.covers)], '0' if self.covers else None)
        c.w[1405].get_buffer().connect('changed', self.update)
        c.w[1405].set_accepts_tab(False)
        c.w[1403].connect('changed', self.update)
        c.w[1401].connect('changed', self.update)
        if self.document:
            c.check(1400, False)
            c.w[1400].connect('toggled', lambda *_: (self.cover_greys(), self.update()))
        t = self.p3 = self.put_page(self.inner('when', 289, 290), '1004', custom={1504: TimeField})
        self.time = t.w[1504]
        now, own = datetime.datetime.now(), self.own.get('when')
        self.time.set(own if isinstance(own, int) else now.hour * 60 + now.minute)
        self.time.changed = lambda: t.check(1503, True)
        t.w[1503].connect('toggled', lambda *_: self.time.set_sensitive(t.check(1503)))
        self.time.set_sensitive(False)
        t.check({'cheap': 1502}.get(own, 1503 if isinstance(own, int) else 1501), True)
        t.text(1506, self.own.get('billing') or self.prefs['user'].get('billing', ''))
        f = self.heading('finish')
        self.p4 = self.put_page(f, '1005', skip=(1801,), white=True, y=6)
        f.at(label('', 300, markup=big % 'Completing the\nSend Fax Wizard'), 193, 13)
        self.dialing()
        self.cover_greys()

    def ready(self, name):
        if name == 'to':
            return bool(len(self.p1.w[1319].get_model())) or bool(self.p1.text(1311).strip() and self.p1.text(1315).strip())
        return True

    def entered(self, name):
        if name == 'to':
            self.p1.sensitive(1318, row_of(self.p1.w[1319]) is not None)
            return self.p1.w[1311]
        if name == 'cover':
            return self.p2.w[1400 if self.document else 1403]
        if name == 'finish':
            self.summary()

    def next_page(self, name):
        if name == 'welcome':
            return 'to'
        if name == 'to':
            if self.p1.text(1315).strip() or self.p1.text(1311).strip():
                if not self.add_row():
                    return None
            return 'cover'
        if name == 'cover':
            if (not self.document or self.p2.check(1400)) and not self.note() and not self.p2.text(1403).strip():
                message(self, T(271), Gtk.MessageType.WARNING, T(253))
                self.p2.w[1403].grab_focus()
                return None
            return 'when'
        if name == 'when':
            return 'finish'
        self.send()
        return None

    # ---- recipients
    def fill_locations(self):
        d = tapi.load()
        self.p1.combo(1321, [(x['id'], x['name']) for x in d['locations']], d['current'] or None)

    def dialing(self, *_):
        on = self.p1.check(1323)
        if on and not tapi.load()['locations'] and not getattr(self, 'asking', False):
            self.asking = True
            if tapirules.first_location(self) is None:
                self.p1.check(1323, False)
                on = False
            self.asking = False
            self.fill_locations()
        for c in (1314, 1313, 1321, 1324):
            self.p1.sensitive(c, on)
        self.p1.sensitive(1322, on)
        self.update()

    def rules(self):
        import subprocess
        p = subprocess.Popen(['paneless-cpl2', 'telephon', '0'])

        def look():
            if p.poll() is None:
                return True
            if self.alive:
                self.fill_locations()
            return False
        GLib.timeout_add(300, look)

    def number(self):
        """(what is stored: canonical or as typed, what is shown); None after a message"""
        n, area = self.p1.text(1315).strip(), self.p1.text(1314).strip()
        if not n:
            self.say(263, 1315)
        elif not re.fullmatch(r"[0-9A-Za-z \-().,+*#!@$/&']+", n) or not tapi.digits(n) and not re.search('[A-Za-z]', n):
            self.say(281, 1315)
        elif not self.p1.check(1323):
            return n, n
        elif not re.fullmatch(r'\d*', area):
            self.say(282, 1314)
        else:
            c = tapi.country(int(self.p1.w[1313].get_active_id() or 1))
            if not area and 'F' in c.far + c.same:
                self.say(264, 1314)
            else:
                full = tapi.canonical(c.code, area, n)
                return full, full
        return None

    def say(self, n, field):
        message(self, T(n), Gtk.MessageType.WARNING, T(253))
        self.p1.w[field].grab_focus()

    def add_row(self):
        name = self.p1.text(1311).strip()
        if not name:
            self.say(262, 1311)
            return False
        n = self.number()
        if n is None:
            return False
        self.p1.w[1319].get_model().append(((n[0], self.p1.check(1323), ''), name, n[1]))
        for c in (1311, 1314, 1315):
            self.p1.text(c, '')
        self.p1.w[1311].grab_focus()
        self.update()
        return True

    def typed(self, *_):
        self.p1.sensitive(1317, bool(self.p1.text(1311).strip() and self.p1.text(1315).strip()))
        self.update()

    def drop_row(self):
        tv = self.p1.w[1319]
        i = row_of(tv)
        if i is not None:
            st = tv.get_model()
            kept, name, shown = st[i][0], st[i][1], st[i][2]
            st.remove(st.get_iter(i))
            self.p1.text(1311, name)                              # it can be changed and added again
            where = tapi.parse(kept[0]) if kept[1] else None
            if where:
                self.p1.text(1314, where[1])
                self.p1.text(1315, where[2])
            else:
                self.p1.text(1315, shown)
        self.update()

    def book(self):
        lost = False
        for c in AddressBook(self).ask():
            n = c[1] or c[2]
            if c[1] and c[2]:
                n = self.which(c)
            if not tapi.digits(n):
                lost = True
                continue
            canonical = tapi.parse(n) is not None
            self.p1.w[1319].get_model().append(((n, canonical, c[5]), c[0], n))
        if lost:
            message(self, T(265), Gtk.MessageType.WARNING, T(253))
        self.update()

    def which(self, c):
        """box 1006: business or home fax number"""
        if self.choice:
            return c[self.choice]
        d = dialog(self, 'faxui', '1006', buttons=())
        p = d.page
        p.text(1700, c[0])
        p.w[1701].set_label('_Business Fax Number: ' + c[1].replace('_', '__'))
        p.w[1702].set_label('_Home Fax Number: ' + c[2].replace('_', '__'))
        p.check(1701, True)
        p.show_all()
        d.run()
        i = 1 if p.check(1701) else 2
        if p.check(1705):
            self.choice = i
        d.destroy()
        return c[i]

    # ---- cover page
    def cover_greys(self):
        on = not self.document or self.p2.check(1400)
        for c in (1407, 1401, 1402, 1403, 1404, 1405):
            if c in self.p2.w:
                self.p2.sensitive(c, on)

    def note(self):
        return self.p2.text(1405).strip()

    def cover(self):
        if self.document and not self.p2.check(1400) or not self.covers:
            return None
        return self.covers[int(self.p2.w[1401].get_active_id() or 0)]

    # ---- the end
    def when(self):
        if self.p3.check(1502):
            return 'cheap', T(298)
        if self.p3.check(1503):
            m = self.time.get()
            t = datetime.datetime.now().replace(hour=m // 60, minute=m % 60, second=0, microsecond=0)
            if t.timestamp() < time.time() - 60:
                t += datetime.timedelta(days=1)
            return t.timestamp(), T(248, TimeField.words(m))
        return 'now', T(299)

    def summary(self):
        p, st = self.p4, self.p1.w[1319].get_model()
        many = len(st) > 1
        none = T(250)
        c = self.cover()
        p.text(1803, self.prefs['user'].get('name') or GLib.get_real_name())
        p.text(1805, T(249) if many else st[0][1])
        p.text(1809, T(249) if many else st[0][2])
        p.text(1813, c[0] if c else none)
        p.text(1810, self.p2.text(1403).strip() if c and self.p2.text(1403).strip() else none)
        p.text(1807, self.when()[1])
        p.text(1814, self.p3.text(1506).strip() or none)

    def send(self):
        user = dict(self.prefs['user'])
        user['name'] = user.get('name') or GLib.get_real_name()
        rows = [(r[0], r[1], r[2]) for r in self.p1.w[1319].get_model()]
        cover, subject, note, billing, (at, _w) = self.cover(), self.p2.text(1403).strip(), self.note(), self.p3.text(1506).strip(), self.when()
        d = tapi.load()
        lid = self.p1.w[1321].get_active_id()
        loc = next((x for x in d['locations'] if str(x['id']) == str(lid)), tapi.current(d))
        doc, pages, name = self.document, self.pages_in, self.doc_name
        draft = self.own.get('quality') == 'draft'

        def run():
            with tempfile.TemporaryDirectory(prefix='fax-') as t:
                for kept, to, shown in rows:
                    dial = tapi.translate(kept[0], loc if kept[1] else None, d['cards'])
                    dial = dial.dial if kept[1] else 'T' * (dial.dial[:1] not in ('T', 'P')) + dial.dial
                    files = []
                    if cover:
                        v = dict(user, to_name=to, to_fax=shown, from_name=user['name'], from_fax=user.get('fax', ''), subject=subject, note=note,
                                 time='%s %s' % (region.short_date(time.time()), region.clock(time.time())), pages=pages + 1)
                        files.append(os.path.join(t, 'cover.pdf'))
                        try:
                            faxcov.pdf(faxcov.load(cover[1]), v, files[0])
                        except (OSError, faxcov.BadCover, cairo.Error) as e:
                            raise faxcore.FaxError(S('faxcover', 2214).replace('%s', cover[0])) from e
                    if doc:
                        files.append(doc)
                    tiff, _n = faxcore.render(files, not draft)
                    faxcore.submit({'dial': dial, 'shown': shown, 'document': name or T(266) + to, 'recipient': {'name': to, 'company': kept[2]},
                                    'sender': {'name': user['name'], 'company': user.get('company', ''), 'department': user.get('department', ''), 'fax': user.get('fax', '')},
                                    'billing': billing, 'subject': subject, 'when': at}, tiff)

        def done(_r):
            faxcore.watch()
            self.destroy()
        self.work(run, done)


css = Gtk.CssProvider()
css.load_from_data(b'.w97-white, .w97-white * { background-color: transparent; }')
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)


def show(what=None):
    if what == '--printed':
        got, fds = faxcore.call('TakePrint')
        if not got[0]:
            raise SystemExit(3)                                   # nothing waits: the Fax Monitor asks again only after a wizard that had something
        import atexit
        import shutil
        d = tempfile.mkdtemp(prefix='fax-')
        atexit.register(shutil.rmtree, d, True)
        with os.fdopen(fds.get(got[3]), 'rb') as f, open(os.path.join(d, 'document.pdf'), 'wb') as out:
            shutil.copyfileobj(f, out)
        first_run()
        return SendFax(os.path.join(d, 'document.pdf'), got[1], got[2])
    if not faxcore.printers():                                    # faxsend.exe 256
        message(None, S('faxsend', 256), Gtk.MessageType.ERROR, S('faxui', 253))
        return None
    first_run()
    return SendFax()
