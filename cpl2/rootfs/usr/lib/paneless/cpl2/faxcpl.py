"""Control Panel > Fax: User Information, Cover Pages, Status Monitor and Advanced Options on their original pages (fax.cpl 401 to 404)."""
import os
import shutil

import faxcore
from cplbase import Gtk, GLib, cpl, dry_spawn, message, pick_tab
from telhelp import ask
from w2kdlg import DlgPage, S, add_page, fit_sheet

FIELDS = {101: 'name', 102: 'fax', 103: 'email', 106: 'title', 104: 'company', 108: 'office', 107: 'department', 110: 'home_phone', 109: 'work_phone', 105: 'address', 111: 'billing'}
CHECKS = {902: 'monitor', 901: 'top', 900: 'icon', 903: 'sound', 905: 'manual'}


def T(n, *a):
    s = S('fax', n)
    for v in a:
        s = s.replace('%s', str(v), 1)
    return s


def yes_no(win, text, title):
    d = Gtk.MessageDialog(transient_for=win, modal=True, message_type=Gtk.MessageType.QUESTION, text=text)
    d.set_title(title)
    d.add_button('_No', Gtk.ResponseType.NO)
    d.add_button('_Yes', Gtk.ResponseType.YES)
    d.set_default_response(Gtk.ResponseType.YES)
    r = d.run()
    d.destroy()
    return r == Gtk.ResponseType.YES


def add_printer(win):
    """Add a Fax Printer: the queue of the printing system; needs a fax modem, as in Windows 2000"""
    import tapi
    if not any(m['dev'] and (m['classes'] is None or m['classes']) for m in tapi.modems()):
        message(win, T(521), Gtk.MessageType.ERROR, T(519))
        return False
    have, n, name = faxcore.printers(), 1, 'Fax'
    while name in have:
        n += 1
        name = 'Fax_(Copy_%d)' % n if n > 1 else name
    if not ask([{'do': 'printer', 'name': name, 'on': True}], win, T(519)):
        return False
    faxcore.watch()
    message(win, T(520), Gtk.MessageType.INFO, T(519))
    return True


class FaxProperties(cpl.Sheet):
    def __init__(self, tab=None):
        super().__init__(T(102), 'paneless-fax', apply_cb=self.store)
        self.d = faxcore.load()
        p = self.p1 = add_page(self, DlgPage('fax', '401'))
        p.icon(213, 'fax-301')
        for cid, key in FIELDS.items():
            p.text(cid, self.d['user'].get(key, GLib.get_real_name() if cid == 101 else ''))     # setup's name, until another is typed
        p.w[105].set_accepts_tab(False)
        p.watch(lambda *_: self.apply.set_sensitive(True))
        c = self.p2 = add_page(self, DlgPage('fax', '403'))
        c.icon(218, 'fax-303')
        self.lb = c.w[250]
        self.fill()
        c.click(251, self.open)
        c.click(252, self.new)
        c.click(253, self.bring)
        c.click(254, self.delete)
        self.lb.get_selection().connect('changed', self.look)
        self.lb.connect('row-activated', lambda *_: self.open())
        m = self.p3 = add_page(self, DlgPage('fax', '402'))
        m.icon(216, 'fax-302')
        for cid, key in CHECKS.items():
            m.check(cid, self.d['monitor'][key])
        m.watch(lambda *_: (self.greys(), self.apply.set_sensitive(True)))
        a = self.p4 = add_page(self, DlgPage('fax', '404'))
        a.icon(258, 'fax-304')
        for cid, pic, cb in ((260, 'paneless-faxserv', lambda: dry_spawn(['paneless-faxserv'])), (263, 'help-contents', lambda: dry_spawn(['paneless-help', 'fax_mgmt_welcome.htm'])),
                             (265, 'paneless-fax', lambda: add_printer(self))):
            for w in a.w[cid].get_children():
                a.w[cid].remove(w)
            i = Gtk.Image.new_from_icon_name(pic, Gtk.IconSize.DND)
            i.set_pixel_size(32)
            a.w[cid].add(i)
            a.click(cid, cb)
        self.connect_after('focus-in-event', lambda *_: self.again())          # the editor may have made a new one
        fit_sheet(self)
        self.show_all()
        self.look()
        self.greys()
        self.apply.set_sensitive(False)
        pick_tab(self, tab)

    def greys(self):
        self.p3.sensitive(901, self.p3.check(902))

    # ---- cover pages
    def fill(self):
        try:
            self.files = sorted(n for n in os.listdir(faxcore.personal()) if n.lower().endswith('.cov'))
        except OSError:
            self.files = []
        self.p2.combo(250, self.files) if isinstance(self.lb, Gtk.ComboBox) else self.rows(self.files)

    def rows(self, names):
        import tapirules
        self.lb.set_headers_visible(False)
        tapirules.table(self.lb, [('', 340)], [(None, n) for n in names])
        self.lb.get_selection().connect('changed', self.look)

    def chosen(self):
        m, it = self.lb.get_selection().get_selected()
        return m[it][1] if it is not None else None

    def look(self, *_):
        n = self.chosen()
        self.p2.sensitive(251, n is not None)
        self.p2.sensitive(254, n is not None)

    def open(self):
        if self.chosen():
            dry_spawn(['paneless-faxcover', os.path.join(faxcore.personal(), self.chosen())])

    def new(self):
        os.makedirs(faxcore.personal(), exist_ok=True)
        dry_spawn(['paneless-faxcover'])

    def again(self):
        n = self.chosen()
        self.fill()
        for r in self.lb.get_model():
            if r[1] == n:
                self.lb.get_selection().select_iter(r.iter)
        self.look()
        return False

    def bring(self):
        d = Gtk.FileChooserDialog(title=T(510), transient_for=self, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Open', Gtk.ResponseType.OK)
        f = Gtk.FileFilter()
        f.set_name(T(511) + ' (*.cov)')
        f.add_pattern('*.[cC][oO][vV]')
        d.add_filter(f)
        r, path = d.run(), d.get_filename()
        d.destroy()
        if r != Gtk.ResponseType.OK or not path:
            return
        name = os.path.basename(path)
        to = os.path.join(faxcore.personal(), name)
        if not name.lower().endswith('.cov'):
            message(self, T(509, '.cov'), Gtk.MessageType.ERROR, T(514))
        elif os.path.exists(to):
            message(self, T(507, name), Gtk.MessageType.ERROR, T(514))
        else:
            try:
                os.makedirs(os.path.dirname(to), exist_ok=True)
                shutil.copyfile(path, to)
            except OSError:
                message(self, T(505, path, to), Gtk.MessageType.ERROR, T(514))
            self.again()

    def delete(self):
        n = self.chosen()
        if n and yes_no(self, T(502, n), T(501)):
            try:
                os.unlink(os.path.join(faxcore.personal(), n))
            except OSError:
                message(self, T(503, n), Gtk.MessageType.ERROR, T(514))
            self.again()

    # ----
    def store(self, *_):
        d = faxcore.load()
        d['user'] = {key: self.p1.text(cid).strip() for cid, key in FIELDS.items() if self.p1.text(cid).strip()}
        d['monitor'] = {key: self.p3.check(cid) for cid, key in CHECKS.items()}
        d['asked'] = True
        faxcore.save(d)
        faxcore.watch()
        self.apply.set_sensitive(False)
        return True


class FaxOptions(cpl.Sheet):
    """Printing Preferences of a Fax printer (faxui.dll box 100): each user's own, for each Fax printer.  The size and the orientation are the
    printing system's, the rest is what the Send Fax Wizard starts with."""

    def __init__(self, queue, parent=None):
        import printadmin
        import tapirules
        from faxwiz import TimeField
        self.q, self.pa = queue, printadmin
        super().__init__('%s Printing Preferences' % queue.replace('_', ' '), 'paneless-fax', apply_cb=self.store, parent=parent)
        d = faxcore.load()
        o = d.get('printers', {}).get(queue, {})
        p = self.p = add_page(self, DlgPage('faxui', '100', custom={310: TimeField}))
        p.icon(1001, 'faxui-1001')
        p.check({'cheap': 301}.get(o.get('when'), 302 if isinstance(o.get('when'), int) else 300), True)
        p.w[310].set(o['when'] if isinstance(o.get('when'), int) else 0)
        at, opt = printadmin.attributes(queue), printadmin.options(queue)
        sizes = opt.get('PageSize')
        p.combo(303, [(c, {'Letter': 'Letter', 'Legal': 'Legal', 'A4': 'A4'}.get(c, c)) for c in sizes.choices] if sizes else [], sizes.value if sizes else None)
        p.combo(304, [('normal', tapirules.S('faxui', 257)), ('draft', tapirules.S('faxui', 258))], o.get('quality', 'normal'))
        p.check(306 if at.get('orientation-requested') == '4' else 305, True)
        p.sensitive(309, False)                                   # a message by e-mail when the fax is sent: nothing here sends mail by itself
        p.text(307, o.get('billing', d['user'].get('billing', '')))
        self.was = (p.w[303].get_active_id(), p.check(306))
        greys = lambda *_: p.sensitive(310, p.check(302))                                   # noqa: E731
        p.watch(lambda *_: (greys(), self.apply.set_sensitive(True)))
        p.w[310].changed = lambda: self.apply.set_sensitive(True)
        fit_sheet(self)
        self.show_all()
        greys()
        self.apply.set_sensitive(False)

    def store(self, *_):
        p, d = self.p, faxcore.load()
        d.setdefault('printers', {})[self.q] = {'when': 'cheap' if p.check(301) else p.w[310].get() if p.check(302) else 'now', 'quality': p.w[304].get_active_id(),
                                                'billing': p.text(307).strip()}
        faxcore.save(d)
        now = (p.w[303].get_active_id(), p.check(306))
        if now != self.was:
            err = self.pa.set_options(self.q, {'PageSize': now[0], 'orientation-requested': '4' if now[1] else '3'}, False)
            if err:
                message(self, err, Gtk.MessageType.ERROR, self.get_title())
                return False
            self.was = now
        self.apply.set_sensitive(False)
        return True
